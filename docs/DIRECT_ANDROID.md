# Direct Android benchmark — 2026-12-16

Code checkpoint 5bfb7d8. Colab regression 84/84 passed. No GitHub Actions, no paid compute.

## Resources
- Ubuntu-packaged AOSP Android platform API 23, AAPT2, APKSigner and zipalign.
- OpenJDK javac/keytool and D8 from Maven Central net.mbonnin.r8:r8:8.3.8. Tested JAR digest a8c90b67361489d16673501796834405c3a84f34f64754a69273695d629bc05b. AOSP R8 source: https://r8.googlesource.com/r8/ . No tool binaries vendored.
- https://github.com/ajinasokan/apkc (MIT): reviewed as a lightweight Android build-system reference; no copied source.
- https://github.com/jordanade/BlackDream (MIT) and https://github.com/gabrielecirulli/2048 (MIT): pinned real benchmark source, notices preserved in APK.

## Actual compiler results
| Field | BlackDream | 2048 |
|---|---|---|
| Source commit | 97850741d35bdd6af2f0f211741ea42008cd1905 | 478b6ec346e3787f589e4af751378d06ded4cbbc |
| Route | android-java | android-web |
| CLI elapsed incl fetch | 7.94 s (repeat after initial 16.53 s compilation) | 26.05 s |
| APK bytes | 12837 | 363271 |
| SHA-256 | c70ead8dd1a8749c28be1ec7a1ba571456cf189dbd1eb6072386d6408d450146 | 0bb62a6039431a180885a5819832372a88e8c7de887a2da31e0dada69989b35c |
| Package | com.blackdream | org.openstore.demo.game2048 |
| Target SDK | 23 | 28 |
| Signature | v1/v2/v3, ephemeral debug key | v1/v2/v3, ephemeral debug key |
| Launchable activity | none (DreamService) | MainActivity |
| Permissions from badging | none | none |
| Queue + private artifact storage | PASS | PASS |
| Install/runtime | NOT TESTED | NOT TESTED |

The first direct BlackDream build took 16.53 s without the CLI. The repeat is not a controlled cold/cached comparison. SHA values are per-build, not expected to reproduce with ephemeral keys. BlackDream's target SDK 23 may be blocked by modern Android install restrictions; it is a screensaver service rather than a standard launchable app. The 2048 WebView wrapper is compiled and structurally verified, not runtime verified. Previous browser 2048 test is distinct.

## Remaining
Modern Android Gradle/AGP and framework builds; newer platform tooling; real emulator/device tests, app-specific functional tests, key management, vulnerability scanning, production isolation, public distribution. Current Colab has no KVM or connected device. No SDK license acceptance was automated; this restricted route uses distro-packaged AOSP components. No automatic distribution approval.
