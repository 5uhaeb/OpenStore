"""Read-only multi-platform route recommendations from repository tree paths.

This is a conservative detector, not proof of buildability. Do not execute
arbitrary repository scripts during classification.
"""
from __future__ import annotations


def _has_any(paths: set[str], candidates: tuple[str, ...]) -> bool:
    return any(candidate in paths for candidate in candidates)


def _any_suffix(paths: set[str], suffixes: tuple[str, ...]) -> bool:
    return any(path.endswith(suffix) for path in paths for suffix in suffixes)


def route_for_paths(paths: set[str]) -> list[dict]:
    """Return meaningful build/migration routes; no code is executed.

    Existing-framework signals take precedence over wrapper suggestions.
    Static file checks may be inaccurate for monorepos or custom layouts.
    """
    routes: list[dict] = []

    def add(framework, targets, readiness, note):
        routes.append({
            "framework": framework,
            "targets": targets,
            "readiness": readiness,
            "note": note,
        })

    native_android = (
        _has_any(paths, ("settings.gradle", "settings.gradle.kts"))
        and "gradlew" in paths
        and any(p.endswith("/src/main/AndroidManifest.xml") for p in paths)
    )
    capacitor = _has_any(paths, (
        "capacitor.config.ts", "capacitor.config.js",
        "capacitor.config.json",
    )) or _any_suffix(paths, (
        "/capacitor.config.ts", "/capacitor.config.js",
        "/capacitor.config.json",
    ))
    tauri = _has_any(paths, ("src-tauri/tauri.conf.json", "src-tauri/tauri.conf.json5"))
    flutter = "pubspec.yaml" in paths and (
        "lib/main.dart" in paths or "android/app/src/main/AndroidManifest.xml" in paths
    )
    expo = _has_any(paths, ("app.json", "app.config.js", "app.config.ts")) and (
        "package.json" in paths
    ) and _has_any(paths, ("expo-env.d.ts", "expo-router/README.md", ".expo/README.md"))
    react_native = (
        "package.json" in paths
        and ("metro.config.js" in paths or "metro.config.cjs" in paths)
        and ("android/app/src/main/AndroidManifest.xml" in paths
             or "ios/Podfile" in paths)
    )
    electron = _has_any(paths, (
        "electron-builder.yml", "electron-builder.yaml",
        "electron-builder.json", "forge.config.js", "forge.config.ts",
    ))
    web = ("package.json" in paths and (
        _has_any(paths, ("index.html", "public/index.html", "src/App.jsx",
                         "src/App.tsx", "app/page.tsx", "pages/index.tsx",
                         "vite.config.ts", "vite.config.js"))
        or "src/index.html" in paths
    )) or ("index.html" in paths and
            any(p.endswith((".css", ".js", ".html")) for p in paths))
    if native_android:
        add("Android Gradle", ["android"], "existing-build",
            "Android SDK/JDK and project-specific dependencies required.")
    if capacitor:
        add("Capacitor", ["android", "ios"], "existing-framework",
            "Check configured platforms and web build output; iOS requires macOS/Xcode.")
    if tauri:
        add("Tauri", ["windows", "macos", "linux", "android", "ios"],
            "existing-framework",
            "Tauri v2 supports these targets; verify project version and configured targets.")
    if flutter:
        add("Flutter", ["android", "ios", "windows", "macos", "linux", "web"],
            "existing-framework",
            "Only configured Flutter targets are buildable; platform SDKs required.")
    if expo:
        add("Expo", ["android", "ios"], "probable-framework",
            "Inspect package dependencies to confirm Expo; platform build setup required.")
    elif react_native:
        add("React Native", ["android", "ios"], "existing-framework",
            "Native platform projects detected; inspect dependencies before building.")
    if electron:
        add("Electron", ["windows", "macos", "linux"], "probable-framework",
            "Desktop build config detected; confirm package scripts and host environment.")
    if web and not any((capacitor, tauri, flutter, expo, react_native, electron)):
        add("Capacitor migration", ["android", "ios"], "conversion-needed",
            "Wrap only authorized, browser-compatible web apps; may require code changes.")
        add("Tauri migration", ["windows", "macos", "linux", "android", "ios"],
            "conversion-needed",
            "Create Tauri host and configure per-platform permissions and native toolchains.")
    if not routes:
        add("Manual port", [], "unsupported",
            "No recognized app framework. Review code, license and platform requirements.")
    return routes
