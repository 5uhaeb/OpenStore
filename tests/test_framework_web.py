import json
from pathlib import Path

import pytest

from repo2app.frameworks.web import detect_web, package_manager_plan, plan_web, validate_web_output


def write(root, name, content):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content) if isinstance(content, dict) else content, encoding='utf-8')


def frontend(root, deps=None, scripts=None):
    package = {'name': 'example', 'license': 'MIT', 'dependencies': deps or {'react': '18.3.1', 'vite': '5.4.0'},
               'scripts': scripts or {'build': 'vite build'}}
    write(root, 'package.json', package)
    write(root, 'package-lock.json', {'name': 'example', 'lockfileVersion': 3})
    write(root, 'index.html', '<html><head></head><body></body></html>')
    return package


def codes(plan):
    return {issue.code for issue in plan.issues}


@pytest.mark.parametrize('dependency,expected', [('react', 'react'), ('vue', 'vue'), ('@angular/core', 'angular'), ('svelte', 'svelte'), ('vite', 'vite')])
def test_detects_frameworks_without_executing(tmp_path, dependency, expected):
    frontend(tmp_path, {dependency: '1.0.0'})
    assert expected in detect_web(tmp_path)


def test_vite_relative_base_and_custom_output(tmp_path):
    frontend(tmp_path)
    write(tmp_path, 'vite.config.ts', 'export default defineConfig({build:{outDir:"www"}})')
    plan = plan_web(tmp_path)
    assert plan.status == 'ready'
    assert plan.output_dirs == ('www',)
    assert plan.commands[-1].argv == ('npm', 'run', 'build', '--', '--base=./')
    assert '--ignore-scripts' in plan.commands[0].argv
    assert not plan.metadata['source_configuration_modified']


@pytest.mark.parametrize('manager,filename,content,declaration,install', [
    ('pnpm', 'pnpm-lock.yaml', 'lockfileVersion: 9.0\n', 'pnpm@9.12.3', '--frozen-lockfile'),
    ('yarn', 'yarn.lock', '# yarn lockfile v1\n', 'yarn@1.22.22', '--ignore-scripts'),
    ('yarn', 'yarn.lock', '__metadata:\n  version: 8\n', 'yarn@4.5.0', '--immutable'),
    ('bun', 'bun.lock', '{"lockfileVersion":1}', 'bun@1.2.0', '--frozen-lockfile'),
    ('bun', 'bun.lockb', 'binary-fixture', 'bun@1.1.0', '--frozen-lockfile'),
])
def test_frozen_manager_install(tmp_path, manager, filename, content, declaration, install):
    pkg = frontend(tmp_path)
    (tmp_path / 'package-lock.json').unlink()
    pkg['packageManager'] = declaration
    write(tmp_path, 'package.json', pkg)
    write(tmp_path, filename, content)
    plan = plan_web(tmp_path)
    assert plan.status == 'ready'
    assert plan.commands[0].argv[0] == manager
    assert install in plan.commands[0].argv


def test_ambiguous_lockfiles_are_not_silently_converted(tmp_path):
    frontend(tmp_path)
    write(tmp_path, 'yarn.lock', '# yarn lockfile v1')
    assert 'package-manager-mismatch' in codes(plan_web(tmp_path))


def test_package_manager_mismatch(tmp_path):
    pkg = frontend(tmp_path)
    pkg['packageManager'] = 'pnpm@9.0.0'
    write(tmp_path, 'package.json', pkg)
    assert 'package-manager-mismatch' in codes(plan_web(tmp_path))


def test_unpinned_package_manager_rejected(tmp_path):
    pkg = frontend(tmp_path)
    pkg['packageManager'] = 'npm@latest'
    write(tmp_path, 'package.json', pkg)
    assert plan_web(tmp_path).status == 'blocked'


def test_missing_lockfile(tmp_path):
    frontend(tmp_path)
    (tmp_path / 'package-lock.json').unlink()
    assert 'missing-lockfile' in codes(plan_web(tmp_path))


def test_bad_npm_lock_version(tmp_path):
    frontend(tmp_path)
    write(tmp_path, 'package-lock.json', {'lockfileVersion': 99})
    assert 'unsupported-lockfile-version' in codes(plan_web(tmp_path))


def test_backend_never_silently_wrapped(tmp_path):
    frontend(tmp_path, {'react': '18', 'express': '4', 'vite': '5'})
    plan = plan_web(tmp_path)
    assert plan.status == 'blocked' and plan.metadata['backend_required']


def test_next_requires_static_export(tmp_path):
    frontend(tmp_path, {'react': '18', 'next': '14'}, {'build': 'next build'})
    assert 'static-export-required' in codes(plan_web(tmp_path))
    write(tmp_path, 'next.config.mjs', 'export default {output:"export"}')
    plan = plan_web(tmp_path)
    assert plan.status == 'ready' and plan.output_dirs == ('out',)
    write(tmp_path, 'app/api/user/route.ts', 'export function GET(){}')
    assert 'backend-required' in codes(plan_web(tmp_path))


def test_nuxt_generate_required(tmp_path):
    frontend(tmp_path, {'vue': '3', 'nuxt': '3'}, {'build': 'nuxt build'})
    assert plan_web(tmp_path).status == 'blocked'
    pkg = json.loads((tmp_path/'package.json').read_text())
    pkg['scripts']['generate'] = 'nuxt generate'
    write(tmp_path, 'package.json', pkg)
    assert plan_web(tmp_path).output_dirs == ('.output/public',)


def test_sveltekit_static_adapter_explicit(tmp_path):
    frontend(tmp_path, {'svelte': '4', '@sveltejs/kit': '2'}, {'build': 'vite build'})
    assert 'static-export-required' in codes(plan_web(tmp_path))
    pkg = json.loads((tmp_path/'package.json').read_text())
    pkg['devDependencies'] = {'@sveltejs/adapter-static': '3'}
    write(tmp_path, 'package.json', pkg)
    write(tmp_path, 'svelte.config.js', "import adapter from '@sveltejs/adapter-static'; export default {kit:{adapter:adapter()}}")
    assert plan_web(tmp_path).status == 'ready'


def test_cra_output_and_history_routing(tmp_path):
    frontend(tmp_path, {'react': '18', 'react-scripts': '5', 'react-router-dom': '6'}, {'build': 'react-scripts build'})
    plan = plan_web(tmp_path)
    assert plan.output_dirs == ('build',)
    assert plan.metadata['spa_fallback'] == 'index.html'


def test_angular_application_builder_browser_dir(tmp_path):
    frontend(tmp_path, {'@angular/core': '19'}, {'build': 'ng build'})
    write(tmp_path, 'angular.json', {'projects': {'example': {'projectType': 'application', 'architect': {'build': {'builder': '@angular/build:application', 'options': {'outputPath': {'base': 'dist/example', 'browser': 'browser'}}}}}}})
    plan = plan_web(tmp_path)
    assert plan.status == 'ready' and plan.output_dirs == ('dist/example/browser',)
    assert '--base-href=./' in plan.commands[-1].argv


def test_angular_ssr_blocked(tmp_path):
    frontend(tmp_path, {'@angular/core': '19'}, {'build': 'ng build'})
    build = {'options': {'server': 'src/server.ts'}}
    write(tmp_path, 'angular.json', {'projects': {'x': {'projectType': 'application', 'architect': {'build': build}}}})
    assert 'backend-required' in codes(plan_web(tmp_path))


def test_vue_custom_directory(tmp_path):
    frontend(tmp_path, {'vue': '3', '@vue/cli-service': '5'}, {'build': 'vue-cli-service build'})
    write(tmp_path, 'vue.config.js', 'module.exports={outputDir:"site",publicPath:"./"}')
    assert plan_web(tmp_path).output_dirs == ('site',)


def test_pwa_without_dependency_execution(tmp_path):
    write(tmp_path, 'index.html', '<html></html>')
    write(tmp_path, 'manifest.webmanifest', {'name': 'Example', 'start_url': './'})
    plan = plan_web(tmp_path)
    assert 'pwa' in detect_web(tmp_path)
    assert plan.status == 'ready' and not plan.commands and plan.output_dirs == ('.',)


def test_workspace_selects_one_frontend_not_root_backend(tmp_path):
    write(tmp_path, 'package.json', {'name': 'root', 'workspaces': ['packages/*'], 'packageManager': 'npm@10.0.0'})
    write(tmp_path, 'package-lock.json', {'lockfileVersion': 3})
    app = tmp_path/'packages/client'
    frontend(app)
    plan = plan_web(tmp_path)
    assert plan.status == 'ready'
    assert plan.metadata['source_root'] == 'packages/client'
    assert plan.commands[-1].argv[:5] == ('npm', '--workspace', 'example', 'run', 'build')
    assert plan.output_dirs == ('packages/client/dist',)


def test_multiple_workspaces_need_explicit_selection(tmp_path):
    write(tmp_path, 'package.json', {'workspaces': ['apps/*']})
    write(tmp_path, 'package-lock.json', {'lockfileVersion': 3})
    frontend(tmp_path/'apps/a')
    frontend(tmp_path/'apps/b')
    assert plan_web(tmp_path).status == 'blocked'
    assert plan_web(tmp_path, workspace='apps/b').status == 'ready'


@pytest.mark.parametrize('out', ['../escape', '/tmp/dist', 'C:/dist', 'dist/../../etc', '..\\escape'])
def test_output_escape_rejected(tmp_path, out):
    frontend(tmp_path)
    write(tmp_path, 'vite.config.js', 'export default {build:{outDir:'+json.dumps(out)+'}}')
    assert plan_web(tmp_path).status == 'blocked'


def test_dynamic_configuration_not_executed(tmp_path):
    frontend(tmp_path)
    write(tmp_path, 'vite.config.js', 'require("fs").writeFileSync("owned","bad");export default {build:{outDir:process.env.OUT}}')
    assert plan_web(tmp_path).status == 'blocked'
    assert not (tmp_path/'owned').exists()


def test_environment_is_explicit_and_secrets_not_read(tmp_path):
    frontend(tmp_path)
    write(tmp_path, 'src/main.js', 'const url=import.meta.env.VITE_API_URL;const x=import.meta.env.MODE;')
    assert 'missing-environment-configuration' in codes(plan_web(tmp_path))
    assert plan_web(tmp_path, env_names={'VITE_API_URL'}).status == 'ready'
    write(tmp_path, '.env', 'SECRET=do-not-print')
    plan = plan_web(tmp_path, env_names={'VITE_API_URL'})
    assert 'environment-review-required' in codes(plan)
    assert 'do-not-print' not in repr(plan)


def test_build_output_local_asset_validation(tmp_path):
    write(tmp_path, 'dist/index.html', '<html><script src="./assets/app.js"></script></html>')
    write(tmp_path, 'dist/assets/app.js', 'console.log("ok")')
    assert validate_web_output(tmp_path, 'dist') == ()
    (tmp_path/'dist/assets/app.js').unlink()
    assert 'missing-local-asset' in {i.code for i in validate_web_output(tmp_path, 'dist')}


def test_build_output_absolute_assets_blocked(tmp_path):
    write(tmp_path, 'dist/index.html', '<html><base href="/"><script src="/assets/a.js"></script><link href="https://cdn.invalid/a.css"></html>')
    assert {'absolute-asset-path', 'absolute-spa-base', 'remote-assets'} <= {i.code for i in validate_web_output(tmp_path, 'dist', spa=True)}


def test_css_relative_parent_assets_and_srcset(tmp_path):
    write(tmp_path, 'dist/index.html', '<link href="assets/main.css"><img srcset="image.png 1x, image2.png 2x">')
    write(tmp_path, 'dist/assets/main.css', 'body{background:url(../image.png)}')
    write(tmp_path, 'dist/image.png', 'fixture')
    write(tmp_path, 'dist/image2.png', 'fixture')
    assert validate_web_output(tmp_path, 'dist') == ()
    (tmp_path/'dist/image2.png').unlink()
    assert 'missing-local-asset' in {i.code for i in validate_web_output(tmp_path, 'dist')}


def test_css_remote_and_escaping_assets(tmp_path):
    write(tmp_path, 'dist/index.html', '<link href="assets/main.css">')
    write(tmp_path, 'dist/assets/main.css', 'body{background:url(https://cdn.invalid/image.png)}')
    assert 'remote-assets' in {i.code for i in validate_web_output(tmp_path, 'dist')}
    write(tmp_path, 'dist/assets/main.css', 'body{background:url(../../outside.png)}')
    assert 'invalid-build-output' in {i.code for i in validate_web_output(tmp_path, 'dist')}


def test_symlink_source_blocked(tmp_path):
    frontend(tmp_path)
    try:
        (tmp_path/'vite.config.js').symlink_to(tmp_path/'package.json')
    except OSError:
        pytest.skip('Host does not permit symlink creation')
    assert plan_web(tmp_path).status == 'blocked'


def test_invalid_and_oversized_manifests(tmp_path):
    write(tmp_path, 'package.json', 'not JSON')
    assert plan_web(tmp_path).status == 'blocked'
    write(tmp_path, 'package.json', ' '*600000)
    assert plan_web(tmp_path).status == 'blocked'


def test_detection_mismatch_and_unknown(tmp_path):
    frontend(tmp_path)
    assert plan_web(tmp_path, framework='angular').status == 'unsupported'
    (tmp_path/'package.json').unlink()
    (tmp_path/'index.html').unlink()
    assert plan_web(tmp_path).status == 'unsupported'
