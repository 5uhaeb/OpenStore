"""Read-only native adapter regressions; these fixtures are not real APK builds."""

import hashlib

import pytest

from repo2app.frameworks.native import detect_native, plan_native


def write(root, files):
    for name, text in files.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8')


def project(root, *, module='app', kotlin=True):
    ext = '.gradle.kts' if kotlin else '.gradle'
    write(root, {
        'settings'+ext: f'include(":{module}")',
        'build'+ext: 'plugins { id("com.android.application") version "8.7.3" apply false }',
        'gradlew': '#!/bin/sh\nexit 99\n',
        'gradle/wrapper/gradle-wrapper.jar': 'fixture, not an executable wrapper',
        'gradle/wrapper/gradle-wrapper.properties': 'distributionUrl=https\\://services.gradle.org/distributions/gradle-8.11.1-bin.zip\ndistributionSha256Sum='+'a'*64+'\n',
        module.replace(':', '/')+'/build'+ext: 'plugins { id("com.android.application") }\nandroid { compileSdk = 35\n defaultConfig { minSdk = 23; targetSdk = 35 } }',
        module.replace(':', '/')+'/src/main/AndroidManifest.xml': '<manifest/>',
        module.replace(':', '/')+'/src/main/java/Activity.java': 'class Activity {}',
    })


def codes(plan):
    return {issue.code for issue in plan.issues}


def test_kotlin_application_plan_is_data_only(tmp_path):
    project(tmp_path)
    assert detect_native(tmp_path)
    result = plan_native(tmp_path)
    assert result.status == 'ready', result.to_dict()
    assert result.requirements['compile_sdk'] == 35
    assert result.requirements['min_sdk'] == 23
    assert result.requirements['min_jdk'] == 17
    assert result.requirements['max_java'] == 23
    assert result.requirements['dsl'] == 'kotlin'
    assert result.commands[0].argv == ('sh', './gradlew', '--no-daemon', '--console=plain', ':app:assembleDebug')
    assert result.metadata['languages'] == ['Java']
    assert result.metadata['runtime_verified'] is False


def test_groovy_nested_module_and_legacy_plugin(tmp_path):
    project(tmp_path, module='mobile:client', kotlin=False)
    write(tmp_path, {'mobile/client/build.gradle': "apply plugin: 'com.android.application'\nandroid { compileSdkVersion 34\n minSdkVersion 21 }"})
    result = plan_native(tmp_path, 'mobile:client')
    assert result.status == 'ready', result.to_dict()
    assert result.commands[0].argv[-1] == ':mobile:client:assembleDebug'
    assert result.artifact_globs == ('mobile/client/build/outputs/apk/debug/*.apk',)


def test_library_only_repository_is_not_installable(tmp_path):
    project(tmp_path)
    write(tmp_path, {'app/build.gradle.kts': 'plugins { id("com.android.library") }\nandroid { compileSdk = 35 }'})
    assert not detect_native(tmp_path)
    assert plan_native(tmp_path).status == 'unsupported'
    assert 'no-application-module' in codes(plan_native(tmp_path))


def test_apply_false_is_not_application(tmp_path):
    project(tmp_path)
    write(tmp_path, {'app/build.gradle.kts': 'plugins { id("com.android.application") apply false }'})
    assert not detect_native(tmp_path)


def test_version_catalog_alias_and_sdk_resolution(tmp_path):
    project(tmp_path, module='client')
    write(tmp_path, {
        'build.gradle.kts': '',
        'gradle/libs.versions.toml': '[versions]\nandroid = "8.8.1"\nsdk = "35"\n[plugins]\nandroid-app = { id = "com.android.application", version.ref = "android" }\nandroid-lib = { id = "com.android.library", version.ref = "android" }',
        'client/build.gradle.kts': 'plugins { alias(libs.plugins.android.app) }\nandroid { compileSdk = libs.versions.sdk.get().toInt() }\nkotlin { jvmToolchain(21) }',
        'client/src/main/kotlin/Main.kt': 'class Main',
    })
    result = plan_native(tmp_path)
    assert result.status == 'ready', result.to_dict()
    assert result.requirements['agp'] == '8.8.1'
    assert result.requirements['min_jdk'] == 21
    assert result.requirements['compile_sdk'] == 35
    assert result.metadata['languages'] == ['Java', 'Kotlin']


def test_multiple_applications_require_selection(tmp_path):
    project(tmp_path)
    write(tmp_path, {'settings.gradle.kts': 'include(":app", ":second")', 'second/build.gradle.kts': 'plugins { id("com.android.application") }\nandroid { compileSdk=35 }', 'second/src/main/AndroidManifest.xml': '<manifest/>'})
    assert 'ambiguous-application-module' in codes(plan_native(tmp_path))
    assert plan_native(tmp_path, ':second').status == 'ready'


@pytest.mark.parametrize('module', ['app;touch bad', '../app', ':app/../other', ':app:$(evil)'])
def test_module_injection_is_blocked(tmp_path, module):
    project(tmp_path)
    assert plan_native(tmp_path, module).status == 'blocked'


@pytest.mark.parametrize('url', [
    'http://services.gradle.org/distributions/gradle-8.11.1-bin.zip',
    'https://evil.example/gradle-8.11.1-bin.zip',
    'https://services.gradle.org/distributions/gradle-latest-bin.zip',
    'https://user:pass@services.gradle.org/distributions/gradle-8.11.1-bin.zip',
    'https://services.gradle.org/distributions/gradle-8.11.1-bin.zip?token=secret',
])
def test_untrusted_or_unpinned_wrapper_url_is_blocked(tmp_path, url):
    project(tmp_path)
    write(tmp_path, {'gradle/wrapper/gradle-wrapper.properties': 'distributionUrl='+url+'\ndistributionSha256Sum='+'a'*64})
    assert 'untrusted-gradle-distribution' in codes(plan_native(tmp_path))


def test_missing_checksum_and_wrapper_jar_block(tmp_path):
    project(tmp_path)
    (tmp_path/'gradle/wrapper/gradle-wrapper.jar').unlink()
    write(tmp_path, {'gradle/wrapper/gradle-wrapper.properties': 'distributionUrl=https\\://services.gradle.org/distributions/gradle-8.11.1-bin.zip'})
    result = plan_native(tmp_path)
    assert {'gradle-checksum-required', 'gradle-wrapper-missing'} <= codes(result)


def test_external_reviewed_checksums_preserve_upstream_source(tmp_path):
    project(tmp_path)
    properties = tmp_path/'gradle/wrapper/gradle-wrapper.properties'
    original = 'distributionUrl=https\\://services.gradle.org/distributions/gradle-8.11.1-bin.zip\n'
    properties.write_text(original)
    jar_hash = hashlib.sha256((tmp_path/'gradle/wrapper/gradle-wrapper.jar').read_bytes()).hexdigest()
    result = plan_native(tmp_path, distribution_sha256='b'*64, wrapper_jar_sha256=jar_hash)
    assert result.status == 'ready', result.to_dict()
    assert result.metadata['distribution_checksum_source'] == 'reviewed-external'
    assert result.metadata['requires_verified_distribution_preflight'] is True
    assert result.metadata['distribution_sha256'] == 'b'*64
    assert properties.read_text() == original


def test_external_checksums_do_not_override_disagreement(tmp_path):
    project(tmp_path)
    assert 'gradle-checksum-conflict' in codes(plan_native(tmp_path, distribution_sha256='b'*64, wrapper_jar_sha256='c'*64))
    assert 'wrapper-jar-checksum-mismatch' in codes(plan_native(tmp_path, wrapper_jar_sha256='c'*64))


def test_external_distribution_requires_wrapper_evidence(tmp_path):
    project(tmp_path)
    assert 'wrapper-jar-checksum-required' in codes(plan_native(tmp_path, distribution_sha256='a'*64))


def test_literal_custom_project_directory(tmp_path):
    project(tmp_path, module='client')
    write(tmp_path, {'settings.gradle.kts': 'include(":app")\nproject(":app").projectDir = file("client")'})
    result = plan_native(tmp_path)
    assert result.status == 'ready', result.to_dict()
    assert result.metadata['module'] == ':app'
    assert result.metadata['module_dir'] == 'client'


def test_project_directory_traversal_is_rejected(tmp_path):
    project(tmp_path)
    write(tmp_path, {'settings.gradle.kts': 'include(":app")\nproject(":app").projectDir = file("../outside")'})
    assert plan_native(tmp_path).status == 'blocked'


def test_dynamic_includes_and_compile_sdk_are_not_guessed(tmp_path):
    project(tmp_path)
    write(tmp_path, {'settings.gradle.kts': 'include(moduleName)'})
    assert plan_native(tmp_path).status == 'blocked'
    write(tmp_path, {'settings.gradle.kts': 'include(":app")', 'app/build.gradle.kts': 'plugins { id("com.android.application") }\nandroid { compileSdk = project.extra["sdk"] }'})
    assert 'compile-sdk-unresolved' in codes(plan_native(tmp_path))


def test_literal_root_ext_sdk_values(tmp_path):
    project(tmp_path, kotlin=False)
    write(tmp_path, {
        'build.gradle': 'buildscript { dependencies { classpath "com.android.tools.build:gradle:8.7.3" } }\next { compileSdkVersion = 35\nminSdkVersion = 24\ntargetSdkVersion = 35 }',
        'app/build.gradle': 'apply plugin: "com.android.application"\nandroid { compileSdkVersion rootProject.ext.compileSdkVersion\ndefaultConfig { minSdkVersion rootProject.ext.minSdkVersion\ntargetSdkVersion rootProject.ext.targetSdkVersion } }',
    })
    result = plan_native(tmp_path)
    assert result.status == 'ready', result.to_dict()
    assert (result.requirements['compile_sdk'], result.requirements['min_sdk'], result.requirements['target_sdk']) == (35, 24, 35)


def test_literal_root_extra_sdk_value(tmp_path):
    project(tmp_path)
    write(tmp_path, {
        'build.gradle.kts': 'plugins { id("com.android.application") version "8.7.3" apply false }\nextra["androidCompileSdk"] = 35',
        'app/build.gradle.kts': 'plugins { id("com.android.application") }\nandroid { compileSdk = rootProject.extra["androidCompileSdk"] as Int }',
    })
    assert plan_native(tmp_path).status == 'ready'


def test_variants_and_dynamic_dependencies_require_review(tmp_path):
    project(tmp_path)
    with (tmp_path/'app/build.gradle.kts').open('a', encoding='utf-8') as out:
        out.write('\nandroid { productFlavors { create("paid") } }\ndependencies { implementation("a.b:thing:1.+") }')
    assert {'android-variant-review', 'dynamic-android-dependency'} <= codes(plan_native(tmp_path))


def test_incompatible_jdk_is_reported(tmp_path):
    project(tmp_path)
    with (tmp_path/'app/build.gradle.kts').open('a', encoding='utf-8') as out:
        out.write('\nkotlin { jvmToolchain(25) }')
    assert 'jdk-gradle-incompatible' in codes(plan_native(tmp_path))


def test_large_config_is_bounded(tmp_path):
    project(tmp_path)
    write(tmp_path, {'settings.gradle.kts': 'x'*(512*1024+1)})
    assert plan_native(tmp_path).status == 'blocked'


def test_symlink_config_is_rejected(tmp_path):
    project(tmp_path)
    target = tmp_path/'elsewhere.gradle'
    target.write_text('plugins { id("com.android.application") }')
    (tmp_path/'app/build.gradle.kts').unlink()
    try:
        (tmp_path/'app/build.gradle.kts').symlink_to(target)
    except OSError:
        pytest.skip('Host does not permit creating symlinks.')
    assert plan_native(tmp_path).status == 'blocked'
