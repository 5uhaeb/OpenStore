"""Conservative command plans for preconfigured projects.
Plans do not install dependencies, accept licenses, or execute source.
Run only on a disposable isolated worker after source and lockfile review.
"""
from dataclasses import dataclass
from pathlib import Path
import json
import tomllib
import shutil

@dataclass(frozen=True)
class Plan:
    framework: str
    target: str
    commands: tuple
    tools: tuple
    output_patterns: tuple

def plan(root, framework, target, host="linux"):
    root=Path(root)
    def exists(p): return (root/p).is_file()
    def require(condition, message):
        if not condition: raise ValueError(message)
    def npm():
        require(exists("package.json") and exists("package-lock.json"),"npm lockfile required")
        return ("npm","ci","--ignore-scripts")
    def dep(name):
        if not exists("package.json"): return False
        data=json.loads((root/"package.json").read_text())
        return any(name in data.get(k,{}) for k in ("dependencies","devDependencies"))
    if target in {"ios","macos"}:
        require(host=="darwin","Apple builds require macOS and Xcode")
    if framework=="capacitor" and target=="android":
        require(dep("@capacitor/core") and dep("@capacitor/cli") and dep("@capacitor/android") and exists("android/gradlew"),"Configured Capacitor Android project required")
        return Plan(framework,target,(npm(),("npm","run","build"),("npx","--no-install","cap","sync","android"),("sh","-c","cd android && ./gradlew --no-daemon assembleDebug")),("node","npm","npx","java"),("android/app/build/outputs/apk/debug/*.apk",))
    if framework=="bubblewrap" and target=="android":
        require(dep("@bubblewrap/cli") and exists("twa-manifest.json"),"Local Bubblewrap CLI and TWA manifest required")
        return Plan(framework,target,(npm(),("npx","--no-install","bubblewrap","build")),("node","npm","npx","java"),("*.apk","*.aab"))
    if framework=="tauri" and target=="linux":
        require(dep("@tauri-apps/cli") and exists("src-tauri/Cargo.toml") and exists("src-tauri/Cargo.lock"),"Configured locked Tauri project required")
        require(host=="linux","Linux adapter requires Linux host")
        return Plan(framework,target,(npm(),("npx","--no-install","tauri","build")),("node","npm","npx","cargo","rustc"),("src-tauri/target/release/bundle/**/*.deb","src-tauri/target/release/bundle/**/*.AppImage"))
    if framework=="flutter" and target=="android":
        require(exists("pubspec.yaml") and exists("pubspec.lock") and (root/"android").is_dir(),"Configured locked Flutter Android project required")
        return Plan(framework,target,(("flutter","pub","get","--enforce-lockfile"),("flutter","build","apk","--debug","--no-pub")),("flutter","java"),("build/app/outputs/flutter-apk/*.apk",))
    if framework in {"expo","react-native"} and target=="android":
        require(dep("react-native") and exists("android/gradlew"),"Existing React Native Android target required")
        if framework=="expo": require(dep("expo"),"Expo dependency required")
        return Plan(framework,target,(npm(),("sh","-c","cd android && ./gradlew --no-daemon assembleDebug")),("node","npm","java"),("android/app/build/outputs/apk/debug/*.apk",))
    if framework=="swift" and target=="ios":
        require(exists("Package.swift") or any(root.glob("*.xcodeproj")),"Swift/Xcode project required")
        require(any(root.glob("*.xcodeproj")),"Explicit Xcode project required")
        raise ValueError("Explicit project, scheme, simulator and signing configuration required; automatic Apple build not supported")
    raise ValueError("Unsupported adapter or target")

def missing_tools(p):
    return [tool for tool in p.tools if shutil.which(tool) is None]
