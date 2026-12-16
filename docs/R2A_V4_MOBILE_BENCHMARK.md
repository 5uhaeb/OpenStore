# R2A V4 — mobile compatibility checkpoint (2026-12-16)

154 tests passed, 8 subtests passed (3.98 s). Colab CPU fallback (Kaggle credentials not available); no Actions jobs invoked. Static builds only, no repository build scripts executed. Main branch unchanged.

Root-origin asset mapping supports root-relative resource URLs and existing local directory index navigation. Pure Java path resolver regression exercises 14 cases, including encoded traversal/separators; actual WebView navigation is not device-tested. Mobile review runs on fresh and cached static APKs and reports heuristic risks. Keyboard use is a review signal, not a determination that an app requires hardware input.

| Repo | Commit | Wall seconds | APK bytes | SHA256 |
|---|---|---:|---:|---|
| jakesgordon/javascript-pong | ca3240536e4f79ab7144388e56ed19de715b6662 | 16.499 | 109600 | 2e262f797045da5ce25b0b09f32c934dd13cf2612595a9f983512c29a40ab4e7 |
| shishkannov/ios-notes | 3d59cd0edb67b3b29eb83fa0048b1b842faaface | 18.791 | 46831 | 3a35ba21e9c5edbad63fd19bcdf2014eb4e7216cfb03c7a08dcf6bfe620de1cc |
| henryhale/basic-calculator | 718ea475dff84d71a9849ee9032e6a3dce0f1088 | 12.032 | 78668 | 792dc4e6a6fa77ef8f616b7cc632cca8ddbd9cd556327d0c728e2e16c72e6529 |

Two builds ran concurrently, so timings cannot be compared directly with earlier serial benchmarks. All MIT upstream license texts inspected, debug signature v1/v2/v3, launcher present, no requested permissions, min 23 target 34. Notes cached build including review 1.397 s, same digest. Pong lacks viewport and uses keyboard controls; calculator references two blocked CDN stylesheets; Notes has keyboard evidence that may be shortcuts or editing logic. No missing local static references detected by heuristic. No app-level runtime/device test, no distribution approval. No automatic touch adaptation or CDN bundling yet. APKs at /content/{pong,notes,calculator}-v4-debug.apk in current Colab.

Next: reviewed pinned offline assets, optional configurable touch controls, device smoke tests, avoid unsafe blanket pruning. Codex owns framework adapters; do not duplicate.
