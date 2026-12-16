# Android acceptance — 2026-12-16

Code checkpoint 22a6a55 on research/kron-bottom-up. 77/77 regression tests passed in Colab. No GitHub Actions or paid compute.

## Real upstream artifact inspection (not a source build)

- Source: https://github.com/TeamNewPipe/NewPipe/releases/tag/v0.29.3
- APK: NewPipe_v0.29.3.apk, 16,980,865 bytes
- SHA-256: 0ab2b9b5103bd3173cb4540f9a2fe660d93a44ac17254e7d13b26d1d8f012192 (matches GitHub release asset digest)
- Package: org.schabi.newpipe, version 0.29.3, version code 1017
- Min SDK 23, target SDK 35; launchable MainActivity
- APKSigner returned zero; v1/v2/v3 verified, v4 false. Certificate SHA-256 cb84069bd68116bafae5ee4ee5b08a567aa6d898404e7cb12f9e756df5cf5cab. Publisher identity not independently established.
- AAPT2 extracted 12 permission declarations. APKSigner emitted warnings concerning v1 signature coverage of META-INF entries; not a safety assessment.
- Tamper experiment: added an entry to a private copy; inspector rejected it because APKSigner returned exit 1.

## Implementation / acceptance

| Requirement | Status |
|---|---|
| APK archive, SHA-256, signature and manifest inspection | 🟩 Real upstream APK verified; tamper rejected |
| Android pipeline handoff, digest-bound inspection and private storage | 🟩 Fixture integration tests |
| Operator Android CLI and source SHA gate | 🟨 CLI available; actual build not run |
| Bounded logs, subprocess timeout and cancellation | 🟩 Local subprocess tests; Docker cleanup not exercised |
| Android Docker worker | 🟨 Hardened argument handling, private fresh staging, commit verification, 30-minute timeout; actual Docker build pending |
| ADB install/launch/cleanup | 🟨 Runner fixture tests; no connected device |
| Release signing and malware/dependency reviews | 🟨 Policy only; real evidence pending |
| Native compile to verified install through engine | ⬜ No verified end-to-end build |

Claude reported a manual architecture-samples APK build in patch 680509a; its binary is not independently available. APK inspector adapted from that patch, with exit-code checking and signature parsing improvements. Current Colab contains Ubuntu's open-source aapt2/apksigner/adb packages, but no Docker, complete modern Android SDK or connected device. SDK and builder image must be provisioned on an authorized disposable build host. No license acceptance was automated. No APK is distributed by this work.
