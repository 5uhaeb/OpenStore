"""Read-only web framework plans. Build commands must run in a reviewed worker.

No config module, package script, dependency installer or source JavaScript is
executed during discovery. ``ready`` means a plan exists, not that an APK works.
"""
from __future__ import annotations

import json
import os
import posixpath
import re
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

from .contracts import BuildPlan, Command, Issue

MAX_FILE = 512 * 1024
MAX_DISCOVERY_FILES = 12000
EXCLUDED = {'.git', 'node_modules', '.next', '.svelte-kit', 'build', 'dist', '.output'}
LOCKS = {'package-lock.json': 'npm', 'npm-shrinkwrap.json': 'npm',
         'pnpm-lock.yaml': 'pnpm', 'yarn.lock': 'yarn', 'bun.lock': 'bun', 'bun.lockb': 'bun'}
SERVER_DEPS = {'express', 'fastify', 'koa', '@hapi/hapi', '@nestjs/core',
               'mongoose', 'mongodb', 'pg', 'mysql', 'mysql2', 'sequelize',
               'typeorm', '@prisma/client', 'better-sqlite3', 'sqlite3',
               'redis', 'ioredis', 'apollo-server', 'nodemailer', 'socket.io'}


def _path(root: Path, name: str) -> Path:
    if '\\' in name or ':' in name or name.startswith('/'):
        raise ValueError('Expected a safe relative path.')
    parts = PurePosixPath(name).parts
    if any(p == '..' for p in parts):
        raise ValueError('Parent traversal is not supported.')
    p = root
    for part in parts:
        p = p / part
        if p.is_symlink():
            raise ValueError('Symbolic links require source review.')
    if not p.resolve().is_relative_to(root.resolve()):
        raise ValueError('Path escapes source root.')
    return p


def _read(root: Path, name: str) -> str:
    p = _path(root, name)
    if not p.is_file():
        return ''
    if p.stat().st_size > MAX_FILE:
        raise ValueError('Manifest/configuration file exceeds read limit: ' + name)
    return p.read_text(encoding='utf-8-sig')


def _json(root: Path, name: str) -> dict:
    raw = _read(root, name)
    value = json.loads(raw) if raw else {}
    if not isinstance(value, dict):
        raise ValueError(name + ' must contain an object.')
    return value


def _root(root) -> Path:
    p = Path(root)
    if p.is_symlink() or not p.is_dir():
        raise ValueError('Source must be an existing nonsymlink directory.')
    return p.resolve()


def _files(root: Path):
    count = 0
    for directory, dirs, names in os.walk(root, followlinks=False):
        for name in dirs + names:
            if (Path(directory) / name).is_symlink():
                raise ValueError('Symbolic links require source review.')
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED and not d.startswith('.env'))
        for name in sorted(names):
            if name.startswith('.env'):
                continue
            count += 1
            if count > MAX_DISCOVERY_FILES:
                raise ValueError('Source tree exceeds web discovery file limit.')
            yield (Path(directory) / name).relative_to(root).as_posix()


def _dependencies(pkg: dict) -> dict:
    deps = {}
    for key in ('dependencies', 'devDependencies', 'peerDependencies'):
        part = pkg.get(key, {})
        if not isinstance(part, dict):
            raise ValueError(key + ' must be an object.')
        deps.update(part)
    return deps


def detect_web(root) -> tuple[str, ...]:
    root = _root(root)
    pkg = _json(root, 'package.json')
    deps = _dependencies(pkg)
    found = [label for label, dep in [('react', 'react'), ('vue', 'vue'),
             ('angular', '@angular/core'), ('svelte', 'svelte'), ('vite', 'vite')]
             if dep in deps]
    if _path(root, 'angular.json').is_file() and 'angular' not in found:
        found.append('angular')
    for name in ('manifest.webmanifest', 'manifest.json', 'public/manifest.webmanifest', 'public/manifest.json'):
        manifest = _json(root, name)
        if manifest.get('name') and manifest.get('start_url'):
            found.append('pwa')
            break
    if not found and _path(root, 'index.html').is_file():
        found.append('static-web')
    return tuple(found)


def package_manager_plan(root) -> tuple[str | None, tuple[Command, ...], dict, tuple[Issue, ...]]:
    """Frozen install commands; lifecycle scripts are never enabled automatically."""
    root = _root(root)
    pkg = _json(root, 'package.json')
    locks = [name for name in LOCKS if _path(root, name).is_file()]
    declared = pkg.get('packageManager')
    meta = {'lockfiles': locks, 'package_manager_declaration': declared,
            'node_engine': (pkg.get('engines') or {}).get('node')}
    managers = {LOCKS[name] for name in locks}
    if len(managers) > 1:
        return None, (), meta, (Issue('package-manager-mismatch', 'Multiple package-manager lockfiles require explicit review.'),)
    if not managers:
        return None, (), meta, (Issue('missing-lockfile', 'A committed package-manager lockfile is required.'),)
    manager = next(iter(managers))
    version = None
    if declared:
        match = re.fullmatch(r'(npm|pnpm|yarn|bun)@(\d+\.\d+\.\d+(?:-[\w.-]+)?)(?:\+[^\s]+)?', str(declared))
        if not match or match[1] != manager:
            return manager, (), meta, (Issue('package-manager-mismatch', 'packageManager must pin the version of the committed lockfile manager.'),)
        version = match[2]
    meta['package_manager_version'] = version
    if manager == 'npm':
        lock = _json(root, 'npm-shrinkwrap.json' if 'npm-shrinkwrap.json' in locks else 'package-lock.json')
        if lock.get('lockfileVersion') not in (1, 2, 3):
            return manager, (), meta, (Issue('unsupported-lockfile-version', 'npm lockfileVersion must be 1, 2, or 3.'),)
        argv = ('npm', 'ci', '--ignore-scripts', '--no-audit', '--no-fund')
    elif manager == 'pnpm':
        text = _read(root, 'pnpm-lock.yaml')
        if not re.search(r'(?m)^lockfileVersion:', text):
            return manager, (), meta, (Issue('invalid-lockfile', 'pnpm lockfile lacks lockfileVersion.'),)
        argv = ('pnpm', 'install', '--frozen-lockfile', '--ignore-scripts')
    elif manager == 'yarn':
        text = _read(root, 'yarn.lock')
        major = int(version.split('.')[0]) if version else 1 if '# yarn lockfile v1' in text else None
        if major == 1:
            argv = ('yarn', 'install', '--frozen-lockfile', '--ignore-scripts')
        elif major and major >= 3 and '__metadata:' in text:
            argv = ('yarn', 'install', '--immutable', '--mode=skip-build')
        else:
            return manager, (), meta, (Issue('unsupported-framework-version', 'Pin Yarn 1 or Yarn 3+ with a matching lockfile.'),)
    else:
        argv = ('bun', 'install', '--frozen-lockfile', '--ignore-scripts')
    return manager, (Command(argv),), meta, ()


def _relative(value: str) -> str:
    value = value.removeprefix('./').rstrip('/')
    if not value or value == '.':
        return '.'
    if '\\' in value or ':' in value or value.startswith('/') or any(p in {'', '..', '.'} for p in value.split('/')):
        raise ValueError('Unsafe output/workspace directory: ' + value)
    return value


def _configs(root: Path, stem: str) -> str:
    return '\n'.join(_read(root, stem + suffix) for suffix in ('.js', '.ts', '.mjs', '.cjs', '.mts'))


def _environment(root: Path, names=()) -> list[str]:
    required = set()
    for name in _files(root):
        if name.endswith(('.js', '.ts', '.jsx', '.tsx', '.mjs', '.vue', '.svelte')) and not re.search(r'(^|/)(?:tests?|__tests__)/|\.(?:test|spec)\.[^.]+$', name):
            text = _read(root, name)
            required.update(re.findall(r'(?:process\.env\.|import\.meta\.env\.)([A-Z][A-Z0-9_]+)', text))
    return sorted(required - {'NODE_ENV', 'BASE_URL', 'MODE', 'DEV', 'PROD', 'SSR'} - set(names))


def _choose_workspace(root: Path, pkg: dict, workspace):
    workspaces = pkg.get('workspaces')
    if not workspaces:
        if workspace:
            raise ValueError('An explicit workspace requires a workspace manifest.')
        return root, '.', pkg
    patterns = workspaces.get('packages', []) if isinstance(workspaces, dict) else workspaces
    if not isinstance(patterns, list) or any(not isinstance(p, str) or '..' in PurePosixPath(p).parts or p.startswith('/') or '\\' in p or ':' in p for p in patterns):
        raise ValueError('Unsupported workspace manifest.')
    candidates = []
    for pattern in patterns:
        if '**' in pattern or pattern.count('*') > 1:
            raise ValueError('Recursive workspace patterns require explicit source-root review.')
        for folder in root.glob(pattern):
            if folder.is_dir() and (folder / 'package.json').is_file():
                relative = folder.relative_to(root).as_posix()
                safe = _path(root, relative)
                data = _json(safe, 'package.json')
                if detect_web(safe) and (data.get('scripts') or {}).get('build'):
                    candidates.append((safe, relative, data))
    candidates = list({c[1]: c for c in candidates}.values())
    if workspace:
        candidates = [c for c in candidates if c[1] == _relative(workspace)]
    if len(candidates) != 1:
        raise ValueError('Select one frontend workspace explicitly; found ' + str(len(candidates)) + '.')
    return candidates[0]


def plan_web(root, framework=None, *, workspace=None, env_names=()) -> BuildPlan:
    """Plan an existing static-export build; never change source configuration."""
    issues = []
    try:
        root = _root(root)
        package = _json(root, 'package.json')
        app, prefix, pkg = _choose_workspace(root, package, workspace)
        frameworks = detect_web(app)
        selected = framework or (next((f for f in frameworks if f != 'pwa'), None) or 'pwa')
        if framework and framework not in frameworks:
            return BuildPlan(framework, 'web', status='unsupported', issues=(Issue('framework-not-detected', 'Requested framework was not detected.'),))
        if not frameworks:
            return BuildPlan('unknown', 'web', status='unsupported', issues=(Issue('framework-not-detected', 'No supported static frontend detected.'),))
        deps = _dependencies(pkg)
        runtime = pkg.get('dependencies', {})
        server = sorted(SERVER_DEPS.intersection(runtime))
        paths = list(_files(app))
        middleware = []
        for name in paths:
            if name.startswith(('server/', 'api/')) and name.endswith(('.js','.mjs','.ts','.cjs')) and not re.search(r'\.(?:test|spec)\.[^.]+$', name):
                if re.search(r'\bconfigure(?:Preview)?Server\b|\bserver\.middlewares\b', _read(app, name)):
                    middleware.append(name)
        if server or middleware or any(p.startswith(('pages/api/', 'app/api/', 'src/app/api/')) or '/+server.' in p or '/+page.server.' in p or '/+layout.server.' in p for p in paths):
            issues.append(Issue('backend-required', 'Backend dependencies or server routes require a running backend; offline wrapping is not equivalent.'))
        if (app / '.env').exists() or any((app / name).exists() for name in ('.env.local', '.env.production')):
            issues.append(Issue('environment-review-required', 'Local environment files must be reviewed and excluded from APK assets.'))
        missing_env = _environment(app, env_names)
        if missing_env:
            issues.append(Issue('missing-environment-configuration', 'Explicit build environment values are required for: ' + ', '.join(missing_env), True))
        scripts = pkg.get('scripts') or {}
        if not isinstance(scripts, dict):
            raise ValueError('scripts must be an object.')
        start = scripts.get('start', '')
        if not isinstance(start, str):
            raise ValueError('start script must be a string.')
        if re.search(r'\b(?:node|nodemon|ts-node)\s+(?!.*(?:react-scripts))', start):
            issues.append(Issue('backend-required', 'The start script launches a server process.'))
        output, args = 'dist', ()
        route = 'static-frontend'
        if 'next' in deps:
            config = _configs(app, 'next.config')
            if not re.search(r'\boutput\s*:\s*[\'"]export[\'"]', config):
                issues.append(Issue('static-export-required', 'Next.js requires an explicit output: export configuration.'))
            if any('next/image' in _read(app, p) for p in paths if p.endswith(('.js', '.jsx', '.ts', '.tsx'))) and not re.search(r'\bunoptimized\s*:\s*true|\bloader\s*:\s*[\'"]custom[\'"]', config):
                issues.append(Issue('static-export-required', 'Next image optimization requires an explicit static-compatible image configuration.'))
            output, route = 'out', 'next-static-export'
        elif 'nuxt' in deps:
            if 'generate' not in scripts:
                issues.append(Issue('static-export-required', 'Nuxt requires a reviewed generate script.'))
            output, route = '.output/public', 'nuxt-static-export'
        elif '@sveltejs/kit' in deps:
            config = _configs(app, 'svelte.config')
            if '@sveltejs/adapter-static' not in config or '@sveltejs/adapter-static' not in deps:
                issues.append(Issue('static-export-required', 'SvelteKit requires an explicitly configured adapter-static.'))
            m = re.search(r'\b(?:pages|assets)\s*:\s*[\'"]([^\'"]+)', config)
            output, route = _relative(m[1]) if m else 'build', 'sveltekit-static-export'
        elif 'vite' in deps:
            config = _configs(app, 'vite.config')
            m = re.search(r'\boutDir\s*:\s*[\'"]([^\'"]+)', config)
            if re.search(r'\boutDir\s*:', config) and not m:
                issues.append(Issue('dynamic-output-directory', 'Vite outDir is dynamic; choose a reviewed build output explicitly.'))
            output = _relative(m[1]) if m else 'dist'
            args = ('--base=./',)
        elif 'angular' in frameworks:
            angular = _json(app, 'angular.json')
            projects = {k: v for k, v in angular.get('projects', {}).items() if isinstance(v, dict) and v.get('projectType') == 'application'}
            if len(projects) != 1:
                issues.append(Issue('ambiguous-project', 'Select a single Angular application before conversion.'))
            else:
                name, project = next(iter(projects.items()))
                build = (project.get('architect') or project.get('targets') or {}).get('build', {})
                options = build.get('options', {})
                production = build.get('configurations', {}).get(build.get('defaultConfiguration', 'production'), {})
                merged = {**options, **production}
                if merged.get('server') or merged.get('ssr') or merged.get('outputMode') == 'server':
                    issues.append(Issue('backend-required', 'Angular server rendering requires static/prerender configuration review.'))
                out = merged.get('outputPath', 'dist/' + name)
                application_builder = str(build.get('builder', '')).endswith(':application')
                if isinstance(out, dict):
                    output = _relative(out.get('base', 'dist/' + name))
                    browser = out.get('browser', 'browser' if application_builder else '')
                    if browser:
                        output += '/' + _relative(browser)
                elif isinstance(out, str):
                    output = _relative(out) + ('/browser' if application_builder else '')
                else:
                    raise ValueError('Angular outputPath must be a string or object.')
                args = ('--base-href=./',)
        elif 'react-scripts' in deps:
            output = 'build'
        elif 'vue' in frameworks:
            config = _configs(app, 'vue.config')
            m = re.search(r'\boutputDir\s*:\s*[\'"]([^\'"]+)', config)
            output = _relative(m[1]) if m else 'dist'
        elif 'svelte' in frameworks:
            config = _configs(app, 'rollup.config')
            m = re.search(r'\bfile\s*:\s*[\'"]([^\'"]+)', config)
            if m and m[1].startswith('public/'):
                output = 'public'
            else:
                issues.append(Issue('unknown-output-directory', 'Svelte without Vite/Kit needs a statically known browser output directory.'))
        commands, tools, manager_meta = (), (), {}
        if pkg:
            manager, installs, manager_meta, manager_issues = package_manager_plan(root)
            issues.extend(manager_issues)
            script = 'generate' if route == 'nuxt-static-export' else 'build'
            if not isinstance(scripts.get(script), str) or not scripts.get(script, '').strip():
                issues.append(Issue('missing-build-script', 'A committed ' + script + ' script is required.'))
            if manager and installs:
                if prefix != '.' and manager not in {'npm', 'pnpm'}:
                    issues.append(Issue('unsupported-workspace', 'Automatic workspace execution currently supports npm and pnpm only.'))
                build = (manager, 'run', script)
                if prefix != '.':
                    name = pkg.get('name')
                    if not isinstance(name, str) or not re.fullmatch(r'(?:@[A-Za-z0-9_][A-Za-z0-9_.-]*/)?[A-Za-z0-9_][A-Za-z0-9_.-]*', name):
                        raise ValueError('Workspace requires a safe package name.')
                    build = ('npm', '--workspace', name, 'run', script) if manager == 'npm' else ('pnpm', '--filter', name, 'run', script)
                commands = installs + (Command(build + (('--',) if manager == 'npm' and args else ()) + args),)
                tools = ('node', manager) if manager != 'bun' else ('bun',)
        else:
            output = '.'
            if not (app / 'index.html').is_file():
                issues.append(Issue('missing-entry', 'Static/PWA source requires index.html.'))
        output = _relative(output)
        relative_output = output if prefix == '.' else prefix if output == '.' else prefix + '/' + output
        _path(root, relative_output)
        spa = any(d in deps for d in ('react-router-dom', 'vue-router', '@angular/router', '@sveltejs/kit'))
        metadata = {**manager_meta, 'detected_frameworks': frameworks, 'source_root': prefix,
                    'static_export': route, 'spa': spa, 'spa_fallback': 'index.html' if spa else None,
                    'asset_base': './' if args else 'validate-built-output',
                    'source_configuration_modified': False, 'lifecycle_scripts_enabled': False,
                    'verification': 'plan-only', 'backend_required': any(i.code == 'backend-required' for i in issues)}
        return BuildPlan(selected, 'web', status='blocked' if issues else 'ready', commands=commands,
                         output_dirs=(relative_output,), tools=tools, requirements={'environment_names': missing_env},
                         issues=tuple(issues), metadata=metadata)
    except (OSError, UnicodeError, ValueError, TypeError, AttributeError) as exc:
        return BuildPlan(framework or 'unknown', 'web', status='blocked', issues=(Issue('invalid-web-source', str(exc)),))


class _Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        keys = ('src', 'poster') + (('href',) if tag == 'link' else ())
        for key in keys:
            if values.get(key):
                self.urls.append(values[key])
        if values.get('srcset') and not values['srcset'].strip().startswith('data:'):
            self.urls.extend(item.strip().split()[0] for item in values['srcset'].split(',') if item.strip())


def validate_web_output(root, output_dir, *, spa=False) -> tuple[Issue, ...]:
    """Check built entry/assets without rewriting output or assuming runtime success."""
    try:
        root = _root(root)
        folder = _path(root, _relative(output_dir))
        html = _read(folder, 'index.html')
        if not html.strip():
            return (Issue('missing-build-output', 'Build output has no index.html.', True),)
        parser = _Assets()
        parser.feed(html)
        issues = []
        for url in parser.urls:
            parsed = urlsplit(url)
            if parsed.scheme in {'data', 'blob'} or url.startswith('#'):
                continue
            if parsed.scheme or parsed.netloc:
                issues.append(Issue('remote-assets', 'Remote asset requires explicit network/runtime review: ' + url[:200]))
                continue
            path = unquote(parsed.path)
            if path.startswith('/'):
                issues.append(Issue('absolute-asset-path', 'Asset base must be relative for offline APK packaging: ' + path[:200], True))
                continue
            if path and not _path(folder, path).is_file():
                issues.append(Issue('missing-local-asset', 'Referenced asset is missing: ' + path[:200]))
        for name in _files(folder):
            if name.endswith('.css'):
                for asset in re.findall(r'url\(\s*[\'"]?([^\)\'"\s]+)', _read(folder, name)):
                    parsed = urlsplit(asset)
                    if parsed.scheme in {'data', 'blob'} or asset.startswith('#'):
                        continue
                    if parsed.scheme or parsed.netloc:
                        issues.append(Issue('remote-assets', 'Remote CSS asset requires explicit network/runtime review: ' + asset[:200]))
                    elif parsed.path.startswith('/'):
                        issues.append(Issue('absolute-asset-path', 'CSS uses a root-absolute asset: ' + asset[:200], True))
                    else:
                        relative = posixpath.normpath(posixpath.join(str(PurePosixPath(name).parent), unquote(parsed.path)))
                        if not _path(folder, relative).is_file():
                            issues.append(Issue('missing-local-asset', 'CSS references a missing asset: ' + relative[:200]))
        # The host must provide index.html fallback for history-mode routes. This is
        # an integration requirement, not an assertion that a browser route worked.
        if spa and '<base' in html.lower():
            bases = re.findall(r'<base\b[^>]*href\s*=\s*[\'"]([^\'"]+)', html, re.I)
            if any(base.startswith('/') or urlsplit(base).scheme for base in bases):
                issues.append(Issue('absolute-spa-base', 'SPA base must be relative; host must implement index.html route fallback.', True))
        return tuple(issues)
    except (OSError, UnicodeError, ValueError) as exc:
        return (Issue('invalid-build-output', str(exc)),)
