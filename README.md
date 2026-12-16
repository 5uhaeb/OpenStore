# OpenStore · Repo2App Alpha

An open-source-first Android marketplace prototype: discover GitHub apps, inspect their provenance, and request a **sandboxed, source-pinned Android build** when no APK exists. Repo2App currently packages browser-ready static sites and plans native Android builds; restricted Java and static web APK compilation verified; general Gradle builds remain unverified. It does **not** automatically port desktop/web code to native Android.

## Scope and progress

🟩 Verified at stated test level · 🟨 Partial / unverified · ⬜ Not implemented

### Repo2App engine (current focus)

| Scope | Status | Evidence / remaining work |
|---|---|---|
| Repository URL validation | 🟩 | Unit tests |
| Repository metadata and release inspection | 🟨 | Fixtures pass; live API rate limit |
| Framework detection and platform routing | 🟩 | Unit tests |
| Static web package generation | 🟩 | MDN Cycle Tracker and 2048 ZIP artifacts in Colab |
| Source attribution and package hashes | 🟩 | Static package tests |
| Build log diagnosis | 🟩 | MIT AndroidForge adapter; missing-SDK and missing-log tests pass |
| Browser runtime and offline smoke test (2048) | 🟩 | Pinned real application tested in Chromium; standalone install pending |
| Standalone browser installation | ⬜ | Actual install test pending |
| Android native source to APK | 🟨 | Direct dependency-free Java route built BlackDream in Colab; modern Gradle source build and device tests pending |
| Direct Java source to signed development APK (BlackDream) | 🟩 | Real pinned repository through queue, compiler, signature verification and artifact store |
| Static web to signed development APK | 🟩 | Five real pinned web repositories built and verified; Android WebView runtime pending |
| Capacitor web to native | 🟨 | Configured-project command planner; actual build pending |
| Tauri desktop/mobile builds | 🟨 | Linux desktop command planner; actual builds pending |
| Flutter / Expo / React Native | 🟨 | Configured Android command planners; actual builds pending |
| Apple artifact generation | 🟨 | Xcode simulator/macOS build plans tested; actual macOS host required |
| Build isolation and queue | 🟨 | SQLite queue, retry, lease fencing and artifact handoff tested; production isolation pending |
| APK signature, permissions and integrity inspection | 🟩 | Real upstream NewPipe v0.29.3 APK verified; modified APK rejected |
| Operator-controlled candidate signing | 🟩 | Real APK re-signed with disposable non-debug test key, pinned certificate verified |
| Release security, vulnerability review and publisher identity | 🟨 | Production key governance and trusted security evidence pending |
| Direct Android build caching | 🟩 | Real cache hit 2.33 s vs 9.89 s uncached; identical hash and certificate |
| Bubblewrap | 🟨 | TWA command planning; compilation pending |
| Dependency scanning | 🟨 | npm lockfile inventory and optional OSV interface; live scanning pending |
| Android device testing | 🟨 | Authorized ADB install/launch/cleanup runner tested with fixtures; no device attached |
| Single-command static PWA conversion (2048) | 🟩 | Real pinned repository to stored package to functional offline Chromium run |
| One-click end-to-end build (all supported routes) | 🟨 | Native and public UI integration pending |
| Approved local artifact export | 🟩 | Component tests: denial, digest recheck, no overwrite |
| Public authenticated downloads | ⬜ | Not exposed |

Last recorded KRON branch Colab regression: **91/91 passed, 0 failed** (2026-12-16; code commit `42517ea`); separate real Chromium smoke test passed. Claude's patch remains separate. See [upstream audit](docs/RESOURCE_AUDIT.md).

### Product scope (18 functional requirements)

| ID | Requirement | Status |
|---|---|---|
| FR-01 | Discover open-source apps | 🟨 |
| FR-02 | Search commercial alternatives | 🟨 |
| FR-03 | Download and install | 🟨 |
| FR-04 | Select individual features | ⬜ |
| FR-05 | Schedule removal | ⬜ |
| FR-06 | Two removal notifications | ⬜ |
| FR-07 | Repo2App conversion | 🟨 |
| FR-08 | Developer attribution | 🟨 |
| FR-09 | Owner claims | ⬜ |
| FR-10 | Automatic release detection | 🟨 |
| FR-11 | Security scanning | ⬜ |
| FR-12 | Download size and storage | 🟨 |
| FR-13 | License verification | 🟨 |
| FR-14 | Registration-free installation | 🟨 |
| FR-15 | Updates and rollback | ⬜ |
| FR-16 | GitHub publishing | 🟨 |
| FR-17 | Permission display | ⬜ |
| FR-18 | Compare alternatives | ⬜ |

No full product requirement has passed end-to-end acceptance. Repo2App is the only active development scope.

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
- **Android temp removal:** requires the device user's confirmation on ordinary Android.

OpenStore does not claim authorship of projects it indexes or builds. Upstream developers retain their licenses and copyright. Community-built artifacts must be labeled unofficial and checked for redistribution obligations. See `docs/UPSTREAM.md`.

No GitHub Actions workflows are included or required.

## Android verification and build entrypoint

On a dedicated disposable Docker host with an operator-provisioned SDK image and trusted host build-tools:

```bash
python -m repo2app.android_cli https://github.com/OWNER/REPO \\
  --commit FULL_REVIEWED_SHA --image openstore-android-builder:local \\
  --build-tools /path/to/android-sdk/build-tools/VERSION \\
  --workdir ./private-builds --authorized
````

The CLI requires the reviewed SHA to match the inspected HEAD, runs a bounded isolated build, verifies one APK with AAPT2 and APKSigner, and stores it privately. Never expose this CLI directly to public users. A successful inspection does not approve distribution. See docs/ANDROID_ACCEPTANCE.md.

## Direct Android build routes (experimental)

On a disposable reviewed-source host, install the Ubuntu open-source tools aapt, apksigner, zipalign, android-sdk-platform-23 and Java. Use the D8/R8 JAR 8.3.8 from Maven Central (net.mbonnin.r8:r8); its tested SHA-256 is pinned in direct_android.py. Review the artifact and its license before use.

```bash
python -m repo2app.direct_cli https://github.com/jordanade/BlackDream \\
  --commit 97850741d35bdd6af2f0f211741ea42008cd1905 --license MIT \\
  --route android-java --platform /usr/lib/android-sdk/platforms/android-23/android.jar \\
  --r8 /path/to/r8.jar --tools /usr/bin --workdir ./private-builds --authorized
```

For reviewed static web repositories use --route android-web plus --package and --name. This is an offline WebView development wrapper without a native bridge or Internet permission, not a universal porting solution. Project-scoped private development keys preserve signing identity across rebuilds. Verified local cache returns identical APK bytes for identical source and toolchain inputs. Forced rebuild hashes may differ. Operator-controlled candidate signing is implemented and tested with a disposable key; production key governance remains pending. No device runtime test yet. See docs/DIRECT_ANDROID.md.
