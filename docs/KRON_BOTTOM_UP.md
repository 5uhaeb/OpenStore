# KRON bottom-up workstream

Branch research/kron-bottom-up. Separate from Claude's platform compilation work.

| Scope | Status |
|---|---|
| Content-addressed artifact storage and archive checks | 🟩 Component tests |
| Durable SQLite job queue, lease fencing, retry and recovery | 🟩 Component tests |
| Cancellation authorization revocation | 🟩 Component tests; process termination pending |
| Fail-closed approval policy bound to artifact digest | 🟩 Policy tests; trusted evidence producers pending |
| Build adapter to private artifact handoff | 🟨 Added; tests pending |
| APK signature verification integration | 🟨 Claude inspector pending integration |
| Dependency scanning and permission review | ⬜ |
| Public downloads and authorization | ⬜ |
| Actual compiler orchestration, process cancellation | ⬜ |

Colab checkpoint eb6598e: 35 passed, 0 failed. No GitHub Actions. Uses SQLite and Python standard library plus existing core. No artifact is automatically approved for distribution. The evidence policy assumes a trusted internal caller; do not expose it as a public endpoint. Archive checks alone do not establish APK validity. Desktop artifact storage is not yet supported. Cancelled workers may leave unreferenced private blobs; garbage collection pending.

Next: validate the handoff against a real static web package, then integrate Claude's build outputs and APK verification after review.
