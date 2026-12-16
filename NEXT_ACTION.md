# Repo2App integration — next actions

Checkpoint f9b08de: 116 combined tests passed; SDK API 35/build-tools 35.0.0 installed in Colab openstore-sdk-build. No integrated Gradle APK yet.

## KRON
- Connect isolated Gradle builder to existing queue, toolchain detection and artifact inspection. Verify exact source SHA and single APK output.
- Implement reviewed F-Droid recipe execution adapter on dedicated isolated host; never execute metadata commands automatically in shared Colab.
- Run real pinned Android builds, record timings, hashes and failures; test on authorized disposable device.

## Claude
- Work from f9b08de on separate branch research/claude-conversion. Implement Capacitor execution, then Flutter and React Native/Expo Android adapters. Reuse existing planner, toolchain and inspection interfaces. No overwrite of KRON worker or queue.
- Pin dependencies, reject unsupported/server-dependent projects, require isolated credential-free execution, retain logs and provenance. Test at least five eligible repositories per route before acceptance; distinguish build, install, launch and functional smoke results.
- Return commits or patch/bundle and benchmark evidence. No paid resources, GitHub Actions or Codex credits.

## Acceptance
All combined tests pass; real pinned source builds, verified APKs, install/launch and functional smoke on disposable device. No claim of production readiness until isolation and security gates pass.
