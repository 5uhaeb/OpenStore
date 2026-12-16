# Modern web-to-APK benchmarks

2026-12-16. Colab with official SDK API 35, build-tools 35.0.0, JDK 21 and checksum-pinned D8 8.3.8. Restricted static wrapper, not arbitrary frontend compilation. Explicit --web-root cycletracker and --target-sdk 35, default target 28 retained for legacy callers. Nested path validation rejects traversal and symlinks; repository license fallback preserved. Cache includes root and target; official SDK apksigner implementation JAR fingerprinted if present.

| Source | Revision | Cold | Cached | Bytes | SHA-256 |
|---|---|---:|---:|---:|---|
| mdn/pwa-examples cycletracker | 8bb6c6f5e4672f0295f1a8ba749a3b6c1f780708 | 17.76s | 4.22s | 55972 | ec082b479bf3256a3ac4a9e573c37f21a2e8ea77ca7e8029eb96c74b6b49797e |
| gabrielecirulli/2048 | 478b6ec346e3787f589e4af751378d06ded4cbbc | 19.59s | 3.00s | 363271 | d1cb9b6b3d77a5b975c94d5d5d97e5f5ceb14d28736b1a6f51f5e4b1460e9e0c |

129/129 regression tests passed. Both APKs signature verified, target 35, min 23, zero manifest permissions; cache returned same hash. Not installed or launched on Android. Browser service worker compatibility, edge-to-edge layouts, relative resource coverage, upstream asset licenses, publisher and actual user functionality not verified. No release approval. Kaggle capability probe completed: CPU4, RAM 32869296 kB, free 19.5 GiB, Java available, Docker/KVM absent and unshare denied.
