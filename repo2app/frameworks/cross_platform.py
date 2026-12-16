"""Read-only Android plans for existing cross-platform application targets.

These plans are not compilation evidence. Dependencies and upstream scripts must
only execute through the framework runner's approved worker boundary.
"""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import yaml

from .contracts import BuildPlan, Command, Issue

MAX_MANIFEST = 512 * 1024
FRAMEWORKS = {"flutter", "react-native", "expo", "capacitor", "cordova"}


def _read(root: Path, name: str) -> str:
    path = root / name
    for part in (path, *path.parents):
        if part == root.parent:
            break
        if part.is_symlink():
            raise ValueError("Symlinked framework manifests require review")
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("Framework path escapes source root")
    if not path.is_file():
        return ""
    if path.stat().st_size > MAX_MANIFEST:
        raise ValueError("Framework manifest exceeds scan limit")
    return path.read_text(encoding="utf-8")


def _json(root: Path, name: str) -> dict:
    text = _read(root, name)
    data = json.loads(text) if text else {}
    if not isinstance(data, dict):
        raise TypeError(name + " must contain an object")
    return data


def _dependencies(pkg: dict) -> dict:
    result = {}
    for name in ("dependencies", "devDependencies"):
        value = pkg.get(name, {})
        if not isinstance(value, dict):
            raise TypeError("Invalid JavaScript dependencies")
        result.update(value)
    return result


def detect_cross(root) -> tuple[str, ...]:
    """Detect dependency-backed frameworks without evaluating executable config."""
    root = Path(root)
    if root.is_symlink():
        raise ValueError("Symlinked cross-platform source root requires review")
    root = root.resolve()
    dependencies = _dependencies(_json(root, "package.json"))
    detected = []
    pubspec = _read(root, "pubspec.yaml")
    if pubspec:
        data = yaml.safe_load(pubspec)
        if isinstance(data, dict) and isinstance(data.get("dependencies"), dict):
            flutter = data["dependencies"].get("flutter")
            if isinstance(flutter, dict) and flutter.get("sdk") == "flutter":
                detected.append("flutter")
    if "expo" in dependencies and "react-native" in dependencies:
        detected.append("expo")
    elif "react-native" in dependencies:
        detected.append("react-native")
    if "@capacitor/core" in dependencies:
        detected.append("capacitor")
    if _read(root, "config.xml") and ("cordova" in dependencies or "cordova-android" in dependencies):
        detected.append("cordova")
    return tuple(detected)


def _blocked(framework: str, code: str, message: str, *, requirements=None, metadata=None):
    return BuildPlan(framework=framework, kind="cross", status="blocked",
                     issues=(Issue(code, message),), requirements=requirements or {}, metadata=metadata or {})


def _javascript(root: Path, pkg: dict) -> tuple[Command, str, dict]:
    """Locked installs with lifecycle execution disabled; no implicit npx downloads."""
    from .web import package_manager_plan
    manager, commands, metadata, issues = package_manager_plan(root)
    if issues or not commands or manager is None:
        raise ValueError("; ".join(issue.message for issue in issues) or "Locked JavaScript install unavailable")
    return commands[0], manager, {**metadata, "package_manager": manager, "lifecycle_scripts": "disabled"}


def _major(version) -> int | None:
    match = re.fullmatch(r"[~^]?(\d+)(?:\.\d+){0,2}(?:-[0-9A-Za-z.-]+)?", str(version))
    return int(match[1]) if match else None


def _native(root: Path, prefix: str):
    from .native import plan_native
    plan = plan_native(root / prefix)
    commands = tuple(replace(command, cwd=prefix if command.cwd == "." else prefix + "/" + command.cwd)
                     for command in plan.commands)
    return plan, commands


def plan_cross(root, framework=None) -> BuildPlan:
    """Plan a committed Android target. No platform migration or scripts execute."""
    label = framework or "cross-platform"
    try:
        root = Path(root)
        if root.is_symlink():
            raise ValueError("Symlinked cross-platform source root requires review")
        root = root.resolve()
        detected = detect_cross(root)
        if framework is None:
            if len(detected) != 1:
                return _blocked(label, "ambiguous-framework", "Select one detected cross-platform framework explicitly.", metadata={"detected": detected})
            framework = label = detected[0]
        if framework not in FRAMEWORKS or framework not in detected:
            return _blocked(label, "framework-not-detected", "Requested cross-platform application was not detected.")
        if framework == "flutter":
            data = yaml.safe_load(_read(root, "pubspec.yaml"))
            lock_text = _read(root, "pubspec.lock")
            if not lock_text:
                return _blocked(label, "missing-lockfile", "Flutter application requires pubspec.lock.")
            lock = yaml.safe_load(lock_text)
            if not isinstance(lock, dict) or not isinstance(lock.get("packages"), dict) or not lock["packages"]:
                return _blocked(label, "invalid-flutter-lockfile", "Flutter lockfile must record resolved packages.")
            if not _read(root, "lib/main.dart"):
                return _blocked(label, "missing-entrypoint", "Flutter application requires lib/main.dart.")
            if not _read(root, "android/gradlew"):
                return _blocked(label, "android-target-missing", "Flutter Android platform must already be committed; migration is not automatic.")
            native, _ = _native(root, "android")
            if native.status != "ready":
                return replace(native, framework=label, kind="cross", metadata={**native.metadata, "android_root": "android"})
            environment = data.get("environment") or {}
            if not isinstance(environment, dict):
                return _blocked(label, "invalid-flutter-environment", "Flutter environment must be a mapping.")
            requirements = {**native.requirements, "flutter_constraint": environment.get("flutter"),
                            "dart_constraint": environment.get("sdk"), "android_root": "android"}
            return BuildPlan(label, "cross", commands=(Command(("flutter", "pub", "get", "--enforce-lockfile")),
                            Command(("flutter", "build", "apk", "--debug", "--no-pub"))),
                            output_dirs=("build/app/outputs/flutter-apk",), artifact_globs=("build/app/outputs/flutter-apk/*.apk",),
                            tools=("flutter", "java"), requirements=requirements,
                            metadata={"migration": False, "runtime_verified": False})
        pkg = _json(root, "package.json")
        dependencies = _dependencies(pkg)
        install, manager, requirements = _javascript(root, pkg)
        target = "platforms/android" if framework == "cordova" else "android"
        if not _read(root, target + "/gradlew"):
            return _blocked(label, "android-target-missing", "Committed Android target required; managed Expo/prebuild and platform migrations require separate review.", requirements=requirements)
        native, android_commands = _native(root, target)
        if native.status != "ready":
            return replace(native, framework=label, kind="cross", requirements={**requirements, **native.requirements}, metadata={**native.metadata, "android_root": target})
        commands = [install]
        metadata = {"migration": False, "runtime_verified": False, "package_manager": manager, "android_root": target}
        if framework in {"react-native", "expo"}:
            if _major(dependencies.get("react-native")) is None:
                return _blocked(label, "unsupported-framework-version", "React Native must use a resolvable registry version, not an unreviewed Git/file alias.")
            if framework == "expo" and _major(dependencies.get("expo")) is None:
                return _blocked(label, "unsupported-framework-version", "Expo must use a resolvable registry version.")
            # Debug RN APKs generally require Metro. Release bundles JS locally;
            # signing is deliberately left to the shared verification pipeline.
            commands.extend(replace(command, argv=tuple(part.replace("assembleDebug", "assembleRelease") for part in command.argv)) for command in android_commands)
            outputs = tuple(pattern.replace("debug", "release") for pattern in native.artifact_globs)
            directories = tuple(directory.replace("debug", "release") for directory in native.output_dirs)
            metadata["js_bundle"] = "release-build-required"
        elif framework == "capacitor":
            versions = [_major(dependencies.get(name)) for name in ("@capacitor/core", "@capacitor/cli", "@capacitor/android")]
            if None in versions or len(set(versions)) != 1:
                return _blocked(label, "capacitor-version-mismatch", "Capacitor core, CLI and Android must have the same resolvable major version.")
            text = ""
            for name in ("capacitor.config.json", "capacitor.config.ts", "capacitor.config.js"):
                text = _read(root, name)
                if text:
                    break
            if re.search(r"\bserver\s*:\s*\{|\"server\"\s*:", text) and re.search(r"\burl\s*:|\"url\"\s*:", text):
                return _blocked(label, "backend-required", "Capacitor server.url must not replace the local application with a remote server.")
            match = re.search(r'''["']?webDir["']?\s*:\s*["']([^"']+)["']''', text)
            if not match:
                return _blocked(label, "web-output-unknown", "Declare a literal reviewed Capacitor webDir.")
            web_dir = match[1]
            if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*(?:/[A-Za-z0-9_][A-Za-z0-9_.-]*)*", web_dir):
                return _blocked(label, "unsafe-web-output", "Capacitor webDir must be a relative directory within the project.")
            if not (root / web_dir).resolve().is_relative_to(root):
                return _blocked(label, "unsafe-web-output", "Capacitor webDir escapes the source tree.")
            scripts = pkg.get("scripts", {})
            if not isinstance(scripts, dict):
                return _blocked(label, "invalid-build-scripts", "JavaScript scripts must be a mapping.")
            if "build" in scripts:
                from .web import plan_web
                frontend = plan_web(root)
                if frontend.status != "ready":
                    return replace(frontend, framework=label, kind="cross")
                if frontend.output_dirs != (web_dir,):
                    return _blocked(label, "web-output-mismatch", "Capacitor webDir does not match the reviewed frontend output directory.")
                commands.extend(frontend.commands[1:])
            elif not _read(root, web_dir + "/index.html"):
                return _blocked(label, "web-output-missing", "Capacitor needs a build script or committed webDir/index.html.")
            commands.append(Command(("node", "node_modules/@capacitor/cli/bin/capacitor", "sync", "android")))
            commands.extend(android_commands)
            outputs = native.artifact_globs
            directories = native.output_dirs
            metadata["web_dir"] = web_dir
        else:
            config = ET.fromstring(_read(root, "config.xml"))
            if config.tag.rsplit("}", 1)[-1] != "widget":
                return _blocked(label, "invalid-cordova-config", "Cordova config.xml must contain a widget.")
            if "cordova" not in dependencies or _major(dependencies.get("cordova-android")) is None:
                return _blocked(label, "cordova-dependencies-missing", "Locked local Cordova CLI and cordova-android dependencies are required.")
            for element in config.iter():
                tag = element.tag.rsplit("}", 1)[-1]
                if tag == "content":
                    src = element.attrib.get("src", "index.html")
                    if re.match(r"^[a-zA-Z][\w+.-]*:", src) or src.startswith("//") or ".." in src.split("/"):
                        return _blocked(label, "backend-required", "Cordova content must reference a local reviewed application.")
                if tag == "plugin" and element.attrib.get("name") not in dependencies:
                    return _blocked(label, "cordova-plugin-unlocked", "Every Cordova plugin must be a lockfile-backed package dependency.")
            commands.append(Command(("node", "node_modules/cordova/bin/cordova", "prepare", "android", "--no-telemetry")))
            commands.extend(android_commands)
            outputs = native.artifact_globs
            directories = native.output_dirs
        return BuildPlan(label, "cross", commands=tuple(commands),
                         output_dirs=tuple(target + "/" + directory for directory in directories),
                         artifact_globs=tuple(target + "/" + pattern for pattern in outputs),
                         tools=tuple(dict.fromkeys(("node", manager) + native.tools)),
                         requirements={**requirements, **native.requirements, "android_root": target}, metadata=metadata)
    except (TypeError, ValueError, OSError, UnicodeError, RecursionError, yaml.YAMLError, ET.ParseError) as exc:
        return _blocked(label, "invalid-framework-manifest", str(exc))
