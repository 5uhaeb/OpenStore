# Dedicated Gradle builder

The Dockerfile.android defines a Linux amd64 builder with JDK 17/21 and Android API 35, with explicit SDK-license acceptance and a pinned command-line tools checksum. On an authorized dedicated disposable Linux Docker host, from the repository root:

```sh
docker build --platform linux/amd64 --build-arg ACCEPT_ANDROID_SDK_LICENSES=yes -f Dockerfile.android -t openstore-android-builder:local .
```

Use repo2app.android_cli with the exact authorized source commit, image, SDK build-tools path on the host and private workdir. Existing custom images need the new /opt/openstore/container_preflight.py and toolchain.py files. Preflight runs after exact source checkout and before Gradle; detects version-catalog compileSdk, selects JDK, rejects known missing SDK platforms and missing aapt2. Unknown requirements remain heuristic. No Docker image build/run occurred in Colab: Docker and user namespaces unavailable. The image uses a mutable base tag and package repositories; not a fully reproducible image or production security boundary. Network access and host output mount require further isolation controls.

## Measured controlled integration

- 124/124 regression tests passed.
- Read-only preflight on android/architecture-samples ee66e1526b84c026615df032c705842b7d2a521f detected Gradle 8.11.1, AGP 8.7.3, compileSdk 35 and Java requirement 17; selected available Java 21. No upstream build scripts executed.
- Local authored Java fixture: warm Gradle build 35.60 s, APK 8,718 bytes, SHA-256 980eaede452c3d49d23b9536bf354e12d6b2ca690b4e3ab18ed226d6628a766a. Same hash as prior cold build. Passed real APK inspection, SQLite job completion and private content-addressed artifact resolution via trusted fixture adapter. Synthetic repository/commit identity used solely for fixture; not upstream provenance. Not a Docker build. No device install/launch or distribution approval.
