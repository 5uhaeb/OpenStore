# OpenStore · Repo2App Alpha

An open-source-first Android marketplace prototype: discover GitHub apps, inspect their provenance, and request a **sandboxed, source-pinned Android build** when no APK exists. Unlike an APK-wrapper, Repo2App only compiles repositories which already contain an Android build project. It does **not** automatically port desktop/web code to native Android.

## Start locally

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python app.py
```
Open http://127.0.0.1:8080. The browser calls the Flask API; GitHub's public API is used for discovery. No tokens are needed for low-volume use. `GITHUB_TOKEN` is optional for API rate limits (server-side only; never send it to the browser).

## Repo2App build, explicitly enabled by the operator

```bash
# inspect first (does not execute repository code)
python -m repo2app.cli inspect https://github.com/TeamNewPipe/NewPipe
# build requires Docker and a Docker image with JDK, Android SDK and preaccepted SDK licenses
# See docs/BUILD_WORKER.md; run only on a dedicated disposable machine.
python -m repo2app.cli build https://github.com/OWNER/ANDROID_REPOSITORY --image openstore-android-builder:local --i-understand-untrusted-code
```

Builds are **never** run by the Flask API. The CLI obtains a Git commit SHA from GitHub, requires a redistributable license, and runs `git checkout` plus Gradle inside a limited Docker container without mounting secrets or the Docker socket. Build container network access is enabled for dependency resolution and is **not an airtight security boundary**. Do not use shared production hosts.

## Multi-platform build routing

The read-only `/api/inspect` endpoint now returns `platform_routes`, based on repository file structure. It recognizes existing Android Gradle, Capacitor, Tauri 2, Flutter, Expo, React Native, Electron, and browser-only web projects. See `docs/MULTIPLATFORM.md`.

**The classifier does not compile or wrap code.** It differentiates an existing build target from an optional migration candidate. A web repository may need work before a wrapper is usable, and a backend-only repository cannot simply become a native mobile app. Real iOS/macOS artifact generation requires an eligible macOS/Xcode build host.

## Feature status

- **Works:** GitHub repository URL validation, metadata + license checks, tree-based Android build detection, multi-platform routing, prebuilt APK release listing, public GitHub search, responsive marketplace UI, deterministic build plans, safety-gated isolated worker, offline unit tests.
- **Not complete:** arbitrary code-to-Android porting, automatic building through the public UI, artifact signing, malware analysis, developer account verification, user-selected module APK generation, native Android store client, unattended removal.
- **Android temp removal:** requires the device user's confirmation on ordinary Android. See `android-client/`.

OpenStore does not claim authorship of projects it indexes or builds. Upstream developers retain their licenses and copyright. Community-built artifacts must be labeled unofficial and checked for redistribution obligations. See `docs/UPSTREAM.md`.

No GitHub Actions workflows are included or required.
