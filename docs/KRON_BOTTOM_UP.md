# KRON bottom-up scope — 2026-12-16

Code checkpoint b91b440: 55/55 tests passed in Colab. Main and Claude patch remain separate.

| Scope | Status |
|---|---|
| Content-addressed artifact storage and archive checks | 🟩 Component tests |
| Durable SQLite queue, lease fencing, retry and recovery | 🟩 Component tests |
| Cancellation authorization revocation | 🟩 Component tests; process termination pending |
| Digest-bound approval policy | 🟩 Policy tests; trusted evidence producers pending |
| Adapter-to-store handoff | 🟩 Real 2048 PWA package tested |
| Capacitor / Bubblewrap / Tauri / Flutter / Expo / React Native | 🟨 Command planners tested; real compilation pending |
| Apple | 🟨 Explicit Xcode simulator/macOS command planning tested; macOS host and actual builds pending |
| Dependency scanning | 🟨 npm inventory and optional OSV CLI; actual scanner run pending |
| Android installation and launch | 🟨 ADB planner tested; real device pending |
| One-command static conversion | 🟨 GitHub pinned commit to stored PWA tested; native and public UI integration pending |
| APK signature verification | 🟨 Claude patch pending integration |
| Public downloads | ⬜ Not exposed |
| Browser runtime/offline acceptance | ⬜ Not tested |

Real single-command Colab benchmark: gabrielecirulli/2048 commit 478b6ec346e3787f589e4af751378d06ded4cbbc, 332653 bytes, 39 entries, SHA-256 8e6f4c6c9b82d8508e33492ecead98a03def4d9abfb552988c2d090496909f5e. Distribution approval false. No native APK built by KRON. No GitHub Actions used.

Do not confuse command planning or ZIP generation with runtime acceptance. Run only reviewed sources on disposable hosts. No public distribution until trusted approval evidence and host isolation are integrated.

## Runtime and export checkpoint

Code commit 364edbc: 58/58 regression tests passed in Colab. Separate opt-in browser smoke test (d0231a3) passed on Chromium 160.0.8195.19 for pinned 2048: page rendering, game state change after keyboard input, service worker control, offline reload and zero JavaScript page errors. Standalone PWA installation not tested. Reproduce with Playwright installed and PYTHONPATH=. python tests/browser_smoke_2048.py on a disposable host.

Local artifact export now enforces digest-bound approval evidence, verifies copied bytes, refuses overwrites and rejects tampered artifacts. Three component tests passed. The approval evidence must come from trusted operators/validators; public authenticated downloads and actual distribution approval are not implemented. No native APK was generated or tested in this checkpoint. No GitHub Actions used.

## Android checkpoint

77/77 regression tests passed at 22a6a55. Real upstream NewPipe APK inspection passed and modified APK rejected. Android CLI, worker hardening and device smoke-test runner added; actual Docker build and device launch pending. See [Android acceptance](ANDROID_ACCEPTANCE.md).

## Direct Android compilation milestone

84/84 tests passed at 5bfb7d8. Real BlackDream Java and 2048 static web sources converted through direct CLI into debug-signed verified APKs and private store. See [DIRECT_ANDROID.md](DIRECT_ANDROID.md). Install/runtime and modern Gradle builds remain pending.

## Android build cache and expanded acceptance

91/91 tests passed at 42517ea. Five real static web repositories and one Java repository built into structurally verified development APKs across checkpoints. Project-specific development certificates, verified cache and disposable non-debug candidate signing passed real artifact tests. See [DIRECT_ANDROID.md](DIRECT_ANDROID.md). Modern Gradle and device runtime are still blocked; production security and public distribution remain unaccepted.
