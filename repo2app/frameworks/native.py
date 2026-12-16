"""Read-only Android Gradle detection and deterministic build plans.

No Gradle script, wrapper, plugin, or repository code is executed during planning.
Values that cannot be established from literals/catalogs are reported as blockers.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from urllib.parse import urlsplit

import tomllib

from repo2app.toolchain import (
    AGP_MIN_JDK,
    GRADLE_MAX_JAVA,
    _lookup,
    _ver,
    detect_requirements,
)

from .contracts import BuildPlan, Command, Issue

MAX_READ = 512 * 1024
MAX_ENTRIES = 6000
MODULE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_-]*(?::[A-Za-z0-9_][A-Za-z0-9_-]*)*")


def _read(root: Path, name: str) -> str:
    relative = Path(name)
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError('Unsafe Android project path.')
    path = root / relative
    for part in [path, *path.parents]:
        if part == root.parent:
            break
        if part.is_symlink():
            raise ValueError('Android source symlinks require explicit review.')
    if not path.resolve().is_relative_to(root):
        raise ValueError('Android source escapes the selected root.')
    if not path.is_file():
        return ''
    if path.stat().st_size > MAX_READ:
        raise ValueError('Android configuration exceeds the bounded read limit.')
    return path.read_text(encoding='utf-8', errors='strict')


def _clean(text: str) -> str:
    return re.sub(r'/\*.*?\*/|(?m:^\s*//[^\n]*)', '', text, flags=re.DOTALL)


def _build_text(root: Path, directory: str) -> tuple[str, str | None]:
    prefix = '' if directory == '.' else directory + '/'
    texts = [(name, _read(root, prefix + name)) for name in ('build.gradle', 'build.gradle.kts')]
    existing = [(name, value) for name, value in texts if value]
    if len(existing) > 1:
        raise ValueError('Both Groovy and Kotlin build files exist for one Android module.')
    return (_clean(existing[0][1]), existing[0][0]) if existing else ('', None)


def _catalog(root: Path) -> dict:
    text = _read(root, 'gradle/libs.versions.toml')
    return tomllib.loads(text) if text else {}


def _plugin(catalog: dict, alias: str) -> dict:
    plugins = catalog.get('plugins', {})
    for name, value in plugins.items():
        if name.replace('-', '.').replace('_', '.') == alias:
            if isinstance(value, str):
                plugin, _, version = value.partition(':')
                return {'id': plugin, 'version': version}
            return value if isinstance(value, dict) else {}
    return {}


def _application(text: str, catalog: dict) -> bool:
    direct = r'''(?:id\s*\(?\s*['"]com\.android\.application['"]\s*\)?|apply\s+plugin\s*:\s*['"]com\.android\.application['"])'''
    for match in re.finditer(direct, text):
        line = text[match.end():].split('\n', 1)[0]
        if not re.search(r'\bapply\s*(?:=\s*)?false\b', line):
            return True
    for match in re.finditer(r'alias\s*\(\s*libs\.plugins\.([\w.]+)\s*\)', text):
        if (_plugin(catalog, match.group(1)).get('id') == 'com.android.application'
                and not re.search(r'\bapply\s*(?:=\s*)?false\b', text[match.end():].split('\n', 1)[0])):
            return True
    return False


def _modules(root: Path, catalog: dict) -> tuple[dict[str, str], str]:
    settings = [_read(root, name) for name in ('settings.gradle', 'settings.gradle.kts')]
    if all(settings):
        raise ValueError('Both settings.gradle and settings.gradle.kts exist.')
    text = _clean(next((value for value in settings if value), ''))
    candidates = {':': '.'}
    for match in re.finditer(r'\binclude\s*(?:\(([^)]*)\)|([^\n]+))', text):
        args = match.group(1) if match.group(1) is not None else match.group(2)
        literals = re.findall(r'''['"](:?[A-Za-z0-9_][A-Za-z0-9_:-]*)['"]''', args)
        remainder = re.sub(r'''['"][^'"]*['"]|[\s,;]''', '', args)
        if remainder or not literals:
            raise ValueError('Dynamic Gradle include expressions require review.')
        for module in literals:
            module = module.lstrip(':')
            if not MODULE.fullmatch(module):
                raise ValueError('Unsafe Gradle module name.')
            candidates[':' + module] = module.replace(':', '/')
    # Literal projectDir mappings are supported; arbitrary settings logic is not evaluated.
    for match in re.finditer(r'''project\s*\(\s*['"](:[\w:-]+)['"]\s*\)\.projectDir\s*=\s*file\s*\(\s*['"]([^'"]+)['"]\s*\)''', text):
        module, directory = match.groups()
        if module not in candidates:
            raise ValueError('projectDir references a module not included in settings.')
        _read(root, directory + '/build.gradle')
        if '\\' in directory or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_./-]*', directory):
            raise ValueError('Unsafe projectDir mapping.')
        candidates[module] = directory.rstrip('/')
    projects = {}
    for module, directory in candidates.items():
        build, _ = _build_text(root, directory)
        if _application(build, catalog):
            projects[module] = directory
    return projects, text


def _integer(text: str, key: str, catalog: dict) -> int | None:
    match = re.search(r'\b' + key + r'(?:Version)?\s*(?:=\s*|\(\s*|\s+)(\d+)\b', text)
    if match:
        return int(match.group(1))
    match = re.search(r'\b' + key + r'(?:Version)?\s*(?:=\s*|\s+)libs\.versions\.([\w.]+)', text)
    if match:
        alias = match.group(1).split('.get')[0]
        for name, value in catalog.get('versions', {}).items():
            if name.replace('-', '.').replace('_', '.') == alias and str(value).isdigit():
                return int(value)
    return None


def _sdk_value(build: str, root_build: str, key: str, catalog: dict) -> int | None:
    value = _integer(build, key, catalog)
    if value is not None:
        return value
    reference = re.search(r'\b' + key + r'''(?:Version)?\s*(?:=|\()?\s*rootProject\.(?:ext\.([\w]+)|extra\[\s*['"]([\w]+)['"]\s*\])''', build)
    if not reference:
        return None
    variable = next(v for v in reference.groups() if v)
    for pattern in [r'\b' + re.escape(variable) + r'\s*=\s*(\d+)\b',
                    r'''['"]''' + re.escape(variable) + r'''['"]\s*\]\s*=\s*(\d+)\b''',
                    r'\b' + re.escape(variable) + r'\s+by\s+extra\(\s*(\d+)\s*\)']:
        match = re.search(pattern, root_build)
        if match:
            return int(match.group(1))
    return None


def _agp(text: str, catalog: dict, detected: str | None) -> str | None:
    for value in catalog.get('plugins', {}).values():
        if not isinstance(value, dict) or value.get('id') != 'com.android.application':
            continue
        version = value.get('version')
        if isinstance(version, dict):
            version = catalog.get('versions', {}).get(version.get('ref'))
        if isinstance(version, str):
            return version
    for pattern in [r'''com\.android\.tools\.build:gradle:([0-9.]+)''', r'''id\s*\(?\s*['"]com\.android\.application['"]\s*\)?\s*version\s*['"]([0-9.]+)['"]''']:
        match = re.search(pattern, text)
        if match:
            return match.group(1)
    return detected


def detect_native(root) -> bool:
    """Recognize application modules only, never library-only Gradle repositories."""
    root = Path(root)
    if root.is_symlink():
        return False
    root = root.resolve()
    try:
        modules, _ = _modules(root, _catalog(root))
        return bool(modules)
    except (ValueError, OSError, UnicodeError):
        return False


def plan_native(root, module=None, *, distribution_sha256=None, wrapper_jar_sha256=None) -> BuildPlan:
    """Plan a pinned-wrapper debug build; worker approval is still mandatory.

    ``module`` accepts ``app``, ``:app`` or nested ``:feature:app``. Root-module
    applications use ``:``. Unknown/flavoured/dynamic configurations are blocked.
    Reviewed external Gradle checksums may be supplied explicitly, without
    rewriting upstream files. They are not fetched or trusted automatically.
    """
    issues = []
    metadata = {'runtime_verified': False, 'apk_generated': False}
    requirements = {}
    try:
        root = Path(root)
        if root.is_symlink():
            raise ValueError('Android source root may not be a symlink.')
        root = root.resolve()
        catalog = _catalog(root)
        modules, settings = _modules(root, catalog)
        metadata['application_modules'] = modules
        if not modules:
            return BuildPlan('android-gradle', 'native', status='unsupported', issues=(Issue('no-application-module', 'No statically identified Android application module; libraries are not installable APKs.'),), metadata=metadata)
        selected = (':' + str(module).lstrip(':')) if module is not None else None
        if selected is not None and (selected != ':' and not MODULE.fullmatch(selected[1:])):
            raise ValueError('Unsafe Android module selection.')
        if selected is None and len(modules) != 1:
            return BuildPlan('android-gradle', 'native', status='blocked', issues=(Issue('ambiguous-application-module', 'Select one application module explicitly.'),), metadata=metadata)
        selected = selected or next(iter(modules))
        if selected not in modules:
            return BuildPlan('android-gradle', 'native', status='blocked', issues=(Issue('unknown-application-module', 'The selected module is not an Android application.'),), metadata=metadata)
        directory = modules[selected]
        build, filename = _build_text(root, directory)
        root_build, _ = _build_text(root, '.')
        blob = root_build + '\n' + build + '\n' + settings
        wrapper = _read(root, 'gradle/wrapper/gradle-wrapper.properties')
        properties = dict(re.findall(r'(?m)^\s*([\w.]+)\s*=\s*([^\r\n]+)', wrapper))
        url = properties.get('distributionUrl', '').replace('\\:', ':')
        parsed = urlsplit(url)
        version = re.fullmatch(r'/distributions/gradle-(\d+(?:\.\d+){1,2})-(?:bin|all)\.zip', parsed.path)
        if parsed.scheme != 'https' or parsed.hostname not in {'services.gradle.org', 'downloads.gradle.org'} or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.port not in {None, 443} or not version:
            issues.append(Issue('untrusted-gradle-distribution', 'A version-pinned HTTPS Gradle distribution from services.gradle.org or downloads.gradle.org is required.'))
        upstream_checksum = properties.get('distributionSha256Sum', '')
        checksum = upstream_checksum
        if distribution_sha256 is not None:
            if not isinstance(distribution_sha256, str) or not re.fullmatch(r'[0-9a-fA-F]{64}', distribution_sha256):
                issues.append(Issue('invalid-external-gradle-checksum', 'External distribution checksum must be an explicitly reviewed SHA256.'))
            elif upstream_checksum and upstream_checksum.lower() != distribution_sha256.lower():
                issues.append(Issue('gradle-checksum-conflict', 'External checksum disagrees with upstream; review the mismatch rather than overwriting it.'))
            else:
                checksum = distribution_sha256.lower()
                if wrapper_jar_sha256 is None:
                    issues.append(Issue('wrapper-jar-checksum-required', 'External distribution verification also requires a reviewed wrapper JAR SHA256.'))
        if not re.fullmatch(r'[0-9a-fA-F]{64}', checksum):
            issues.append(Issue('gradle-checksum-required', 'A reviewed distributionSha256Sum is required; obtain it from Gradle, never invent or disable verification.', True))
        for name in ('gradlew', 'gradle/wrapper/gradle-wrapper.jar'):
            present = (root / name).is_file() if name.endswith('.jar') else bool(_read(root, name))
            if not present:
                issues.append(Issue('gradle-wrapper-missing', f'Missing {name}; wrapper files must come from reviewed source.'))
        jar = root / 'gradle/wrapper/gradle-wrapper.jar'
        if jar.is_symlink() or (jar.exists() and jar.stat().st_size > 2 * 1024 * 1024):
            raise ValueError('Unsafe Gradle wrapper JAR.')
        if wrapper_jar_sha256 is not None:
            if not isinstance(wrapper_jar_sha256, str) or not re.fullmatch(r'[0-9a-fA-F]{64}', wrapper_jar_sha256):
                issues.append(Issue('invalid-wrapper-jar-checksum', 'Expected wrapper JAR checksum must be a reviewed SHA256.'))
            elif jar.is_file() and hashlib.sha256(jar.read_bytes()).hexdigest() != wrapper_jar_sha256.lower():
                issues.append(Issue('wrapper-jar-checksum-mismatch', 'Wrapper JAR differs from the explicitly reviewed expected checksum.'))
        manifest = ('' if directory == '.' else directory + '/') + 'src/main/AndroidManifest.xml'
        if not _read(root, manifest):
            issues.append(Issue('android-manifest-missing', 'Selected module has no main AndroidManifest.xml.'))
        if re.search(r'\bproductFlavors\b|\bdynamicFeatures\b|\bsplits\s*\{', build):
            issues.append(Issue('android-variant-review', 'Flavours, dynamic features or APK splits require explicit variant/output selection.'))
        if re.search(r'''['"][\w.\-]+:[\w.\-]+:(?:[^'"]*\+[^'"]*|[^'"]*SNAPSHOT|latest\.[^'"]+)['"]''', blob, re.IGNORECASE):
            issues.append(Issue('dynamic-android-dependency', 'Dynamic or SNAPSHOT dependency versions require pinning and review.'))
        if re.search(r'\bprojectDir\s*=', settings) and len(re.findall(r'\bprojectDir\s*=', settings)) != len(re.findall(r'''\.projectDir\s*=\s*file\s*\(\s*['"][^'"]+['"]\s*\)''', settings)):
            issues.append(Issue('dynamic-project-directory', 'Non-literal projectDir mapping requires review.'))
        requirements = detect_requirements(root)
        requirements['gradle'] = version.group(1) if version else None
        requirements['agp'] = _agp(blob, catalog, requirements.get('agp'))
        requirements['compile_sdk'] = _sdk_value(build, root_build, 'compileSdk', catalog)
        requirements['min_sdk'] = _sdk_value(build, root_build, 'minSdk', catalog)
        requirements['target_sdk'] = _sdk_value(build, root_build, 'targetSdk', catalog)
        requirements['dsl'] = 'kotlin' if filename == 'build.gradle.kts' else 'groovy'
        build_tools = re.search(r'''buildToolsVersion\s*(?:=|\()?\s*['"]([\d.]+)['"]''', build)
        requirements['build_tools'] = build_tools.group(1) if build_tools else None
        toolchains = [int(v) for pattern in [r'jvmToolchain\s*\(\s*(\d+)\s*\)', r'JavaLanguageVersion\.of\(\s*(\d+)\s*\)'] for v in re.findall(pattern, blob)]
        requirements['min_jdk'] = max([_lookup(AGP_MIN_JDK, _ver(requirements['agp'])) or 8, *toolchains])
        requirements['max_java'] = _lookup(GRADLE_MAX_JAVA, _ver(requirements['gradle']))
        requirements['java_toolchain'] = max(toolchains) if toolchains else requirements.get('java_toolchain')
        requirements['agp_detected'] = requirements['agp'] is not None
        requirements['has_wrapper'] = (root / 'gradlew').is_file() and jar.is_file()
        if requirements['compile_sdk'] is None:
            issues.append(Issue('compile-sdk-unresolved', 'compileSdk must be a literal or a resolved version-catalog value.'))
        if requirements['agp'] is None or not re.fullmatch(r'\d+\.\d+(?:\.\d+)?', requirements['agp']):
            issues.append(Issue('android-plugin-unresolved', 'An exact Android Gradle Plugin version is required.'))
        if requirements['max_java'] and requirements['min_jdk'] > requirements['max_java']:
            issues.append(Issue('jdk-gradle-incompatible', 'Required JDK cannot run the pinned Gradle version.', True))
        count = 0
        languages = set()
        source_dir = root / ('' if directory == '.' else directory) / 'src'
        if source_dir.is_dir():
            for item in source_dir.rglob('*'):
                count += 1
                if count > MAX_ENTRIES:
                    raise ValueError('Android module exceeds the bounded source scan limit.')
                if item.is_symlink():
                    raise ValueError('Android source symlinks require review.')
                if item.suffix in {'.java', '.kt'}:
                    languages.add('Kotlin' if item.suffix == '.kt' else 'Java')
        metadata.update(module=selected, module_dir=directory, languages=sorted(languages), distribution_url=url, distribution_sha256=checksum, dependency_resolution='Gradle uses reviewed declared repositories and pinned wrapper; no automatic dependency rewrites.')
        metadata['distribution_checksum_source'] = 'upstream' if upstream_checksum else 'reviewed-external' if distribution_sha256 is not None else 'missing'
        metadata['wrapper_jar_expected_sha256'] = wrapper_jar_sha256
        metadata['requires_verified_distribution_preflight'] = not bool(upstream_checksum)
        metadata['toolchain_detection'] = 'Static heuristics; dependency resolution and compilation must be verified by the worker.'
        prefix = '' if directory == '.' else directory + '/'
        task = ('' if selected == ':' else selected) + ':assembleDebug'
        return BuildPlan('android-gradle', 'native', status='blocked' if issues else 'ready',
                         commands=(Command(('sh', './gradlew', '--no-daemon', '--console=plain', task)),),
                         output_dirs=(prefix + 'build/outputs/apk/debug',),
                         artifact_globs=(prefix + 'build/outputs/apk/debug/*.apk',),
                         tools=('sh', 'java'), requirements=requirements, issues=tuple(issues), metadata=metadata)
    except (ValueError, OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        return BuildPlan('android-gradle', 'native', status='blocked', issues=(Issue('android-configuration-review', str(exc)),), requirements=requirements, metadata=metadata)
