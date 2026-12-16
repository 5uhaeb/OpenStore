"""Synthetic planner fixtures; these tests do not claim APK compilation."""
import json

import pytest

from repo2app.frameworks.cross_platform import detect_cross, plan_cross


def put(root, path, text):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def native(root, prefix="android"):
    put(root, prefix + "/settings.gradle", "include ':app'\n")
    put(root, prefix + "/build.gradle", "plugins { id 'com.android.application' version '8.6.1' apply false }")
    put(root, prefix + "/app/build.gradle", "plugins { id 'com.android.application' }\nandroid { compileSdk 35; defaultConfig { minSdk 23; targetSdk 35 } }")
    put(root, prefix + "/app/src/main/AndroidManifest.xml", '<manifest package="org.example.test"><application/></manifest>')
    put(root, prefix + "/gradlew", "#!/bin/sh\nexit 1\n")
    put(root, prefix + "/gradle/wrapper/gradle-wrapper.jar", "unit-fixture-not-executed")
    put(root, prefix + "/gradle/wrapper/gradle-wrapper.properties", "distributionUrl=https\\://services.gradle.org/distributions/gradle-8.7-bin.zip\ndistributionSha256Sum=" + "a" * 64)


def package(root, dependencies, manager="npm", extra=None):
    data = {"dependencies": dependencies, **(extra or {})}
    put(root, "package.json", json.dumps(data))
    if manager == "npm":
        put(root, "package-lock.json", json.dumps({"lockfileVersion": 3, "packages": {"": {"dependencies": dependencies}}}))
    elif manager == "pnpm":
        put(root, "pnpm-lock.yaml", "lockfileVersion: '9.0'\n")
    elif manager == "yarn":
        put(root, "yarn.lock", "# yarn lockfile v1\n")


def test_react_native_release_bundles_javascript(tmp_path):
    native(tmp_path)
    package(tmp_path, {"react-native": "0.76.1"})
    assert detect_cross(tmp_path) == ("react-native",)
    plan = plan_cross(tmp_path)
    assert plan.status == "ready", plan.issues
    assert plan.commands[0].argv[:2] == ("npm", "ci")
    assert "--ignore-scripts" in plan.commands[0].argv
    assert plan.commands[-1].cwd == "android"
    assert ":app:assembleRelease" in plan.commands[-1].argv
    assert plan.artifact_globs == ("android/app/build/outputs/apk/release/*.apk",)
    assert plan.output_dirs == ("android/app/build/outputs/apk/release",)
    assert not plan.metadata["runtime_verified"]


def test_expo_is_detected_before_react_native(tmp_path):
    package(tmp_path, {"react-native": "0.76.1", "expo": "~52.0.0"})
    assert detect_cross(tmp_path) == ("expo",)
    assert plan_cross(tmp_path).issues[0].code == "android-target-missing"
    native(tmp_path)
    assert plan_cross(tmp_path).status == "ready"


def test_flutter_locked_existing_android(tmp_path):
    put(tmp_path, "pubspec.yaml", "name: sample\nenvironment:\n  sdk: '>=3.0.0 <4.0.0'\ndependencies:\n  flutter:\n    sdk: flutter\n")
    put(tmp_path, "pubspec.lock", "packages:\n  flutter:\n    source: sdk\n    version: 0.0.0\n")
    put(tmp_path, "lib/main.dart", "void main() {}")
    native(tmp_path)
    plan = plan_cross(tmp_path)
    assert plan.status == "ready", plan.issues
    assert plan.framework == "flutter"
    assert plan.commands[0].argv == ("flutter", "pub", "get", "--enforce-lockfile")
    assert "--no-pub" in plan.commands[-1].argv
    assert plan.artifact_globs == ("build/app/outputs/flutter-apk/*.apk",)
    (tmp_path / "pubspec.lock").unlink()
    assert plan_cross(tmp_path).issues[0].code == "missing-lockfile"


def test_flutter_package_is_not_mistaken_for_application(tmp_path):
    put(tmp_path, "pubspec.yaml", "dependencies:\n  flutter:\n    sdk: flutter\n")
    put(tmp_path, "pubspec.lock", "packages:\n  flutter:\n    source: sdk\n")
    assert plan_cross(tmp_path).issues[0].code == "missing-entrypoint"


def test_capacitor_uses_local_cli_and_literal_webdir(tmp_path):
    native(tmp_path)
    package(tmp_path, {"@capacitor/core": "^7.0.0", "@capacitor/cli": "7.0.1", "@capacitor/android": "7.1.0"})
    put(tmp_path, "capacitor.config.ts", "export default { webDir: 'www' };")
    put(tmp_path, "www/index.html", "<h1>Hello</h1>")
    plan = plan_cross(tmp_path)
    assert plan.status == "ready", plan.issues
    assert plan.metadata["web_dir"] == "www"
    assert plan.commands[1].argv == ("node", "node_modules/@capacitor/cli/bin/capacitor", "sync", "android")
    assert all("npx" not in command.argv and "--privileged" not in command.argv for command in plan.commands)


@pytest.mark.parametrize("config,code", [
    ("{webDir:'../private'}", "unsafe-web-output"),
    ("{webDir:'/tmp/output'}", "unsafe-web-output"),
    ("{webDir: process.env.OUTPUT}", "web-output-unknown"),
    ("{webDir:'dist',server:{url:'https://example.org'}}", "backend-required"),
])
def test_capacitor_configuration_blockers(tmp_path, config, code):
    native(tmp_path)
    package(tmp_path, {"@capacitor/core": "7", "@capacitor/cli": "7", "@capacitor/android": "7"})
    put(tmp_path, "capacitor.config.js", config)
    assert plan_cross(tmp_path).issues[0].code == code


def test_capacitor_versions_must_align(tmp_path):
    native(tmp_path)
    package(tmp_path, {"@capacitor/core": "7", "@capacitor/cli": "6", "@capacitor/android": "7"})
    assert plan_cross(tmp_path).issues[0].code == "capacitor-version-mismatch"


def test_cordova_existing_target(tmp_path):
    native(tmp_path, "platforms/android")
    package(tmp_path, {"cordova": "12.0.0", "cordova-android": "13.0.0"})
    put(tmp_path, "config.xml", '<widget xmlns="http://www.w3.org/ns/widgets" id="org.example.app"><content src="index.html"/></widget>')
    plan = plan_cross(tmp_path)
    assert plan.status == "ready", plan.issues
    assert plan.commands[1].argv[1] == "node_modules/cordova/bin/cordova"
    assert plan.commands[-1].cwd == "platforms/android"
    assert plan.artifact_globs == ("platforms/android/app/build/outputs/apk/debug/*.apk",)


def test_remote_cordova_is_not_a_local_application(tmp_path):
    native(tmp_path, "platforms/android")
    package(tmp_path, {"cordova": "12", "cordova-android": "13"})
    put(tmp_path, "config.xml", '<widget><content src="https://example.org"/></widget>')
    assert plan_cross(tmp_path).issues[0].code == "backend-required"


@pytest.mark.parametrize("manager", ["pnpm", "yarn"])
def test_non_npm_locked_install(tmp_path, manager):
    native(tmp_path)
    package(tmp_path, {"react-native": "0.76.1"}, manager)
    assert plan_cross(tmp_path).commands[0].argv[0] == manager


def test_package_manager_mismatch_and_multiple_locks(tmp_path):
    native(tmp_path)
    package(tmp_path, {"react-native": "0.76.1"}, extra={"packageManager": "pnpm@9.0.0"})
    assert plan_cross(tmp_path).status == "blocked"
    put(tmp_path, "yarn.lock", "# duplicate family")
    assert plan_cross(tmp_path).status == "blocked"


def test_unreviewed_framework_version(tmp_path):
    native(tmp_path)
    package(tmp_path, {"react-native": "git+https://example.org/fork.git"})
    assert plan_cross(tmp_path).issues[0].code == "unsupported-framework-version"


def test_manifest_size_and_malformed_data_are_structured(tmp_path):
    put(tmp_path, "package.json", "{" + "x" * (512 * 1024))
    assert plan_cross(tmp_path).status == "blocked"
    put(tmp_path, "package.json", "[]")
    assert plan_cross(tmp_path).issues[0].code == "invalid-framework-manifest"


def test_requested_framework_must_be_detected(tmp_path):
    assert plan_cross(tmp_path, "flutter").issues[0].code == "framework-not-detected"
