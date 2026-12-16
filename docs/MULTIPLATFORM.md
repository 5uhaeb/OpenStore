# Multi-platform Repo2App routing (alpha)

OpenStore is a **source-to-app orchestrator**, not a magic converter.

## Selection algorithm

1. Inspect GitHub's public repository metadata and default-branch source tree without running code.
2. Pin the source to a full Git SHA and check licensing; uncertain permission blocks community artifact distribution.
3. Identify existing framework/project signals, then report potential targets, conversion effort and missing prerequisites.
4. Prefer source-native builds over wrappers. Offer web wrappers only for repositories containing a plausible web frontend.
5. Never initiate a build from the public web server. Explicit worker authorization, isolation and artifact inspection are required.

| Source | Targets reported | Practical caveat |
| --- | --- | --- |
| Gradle Android | Android | Debug APK only; SDK/license prerequisites |
| Capacitor | Android / iOS | Requires existing compatible web app and native project setup |
| Tauri 2 | Windows / macOS / Linux / Android / iOS | Requires configured targets; version not yet checked by classifier |
| Flutter | Android / iOS / Windows / macOS / Linux / web | Platforms must be configured; rewriting non-Flutter code isn't automatic |
| React Native, Expo | Android / iOS | Version, dependencies and platform assets need inspection |
| Electron | Windows / macOS / Linux | Electron desktop, usually bigger bundles |
| Generic web app | Candidate Capacitor/Tauri migration | Not instantly buildable; permissions, routing and APIs may require changes |
| Unrecognized | Manual port | No automatic conversion claim |

## Reference projects and licensing

- Capacitor: https://github.com/ionic-team/capacitor
- Tauri: https://github.com/tauri-apps/tauri
- Flutter: https://github.com/flutter/flutter
- Expo: https://github.com/expo/expo
- React Native: https://github.com/facebook/react-native
- Pake: https://github.com/tw93/Pake (GPL-3.0 with an output exception; no code copied)
- WebToApp and web2app.studio: research references only; do not assume output is a native app or that licenses permit embedding.

This implementation **does not vendor** framework code or copyrighted sources. Native platform build hosts are needed for corresponding targets; in particular macOS/iOS builds usually require a Mac and Xcode. Do not use GitHub Actions; use dedicated Colab or other sandbox for experimental builds, or per-platform builders.

## Safety

Source availability is not proof of distributable ownership or safe code. Classification is advisory, and APKs from third-party releases remain unverified. Future milestones: inspect package manifests, add reliable SDK/toolchain selectors, privilege-separated worker queue, malware scanning, signing policy, owner claims, actual artifacts, Open Temp Android UX.
