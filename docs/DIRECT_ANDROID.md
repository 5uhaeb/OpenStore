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

## Expanded Android benchmark and signing/cache checkpoint

Code checkpoint 42517ea: 91/91 regression tests passed. Six distinct pinned repositories have produced development APKs across the direct routes; five are static web wrappers, one is Java. This is a build/inspection benchmark, not an Android functionality pass or a statistically representative success rate.

| Additional source | Commit | License metadata | CLI seconds | APK bytes | SHA-256 |
|---|---|---|---:|---:|---|
| jakesgordon/javascript-tetris | e5c0c42f7dac0f3514a55eff656c6e22e95d68ed | MIT | 11.53 | 66285 | 46afc2ea0c58883b2d8da3f1298f5c4e19a361ef55283ffbcfe522ea079746ef |
| jakesgordon/javascript-racer | 3e8a060b5900755db27f899612a74a77427c853e | MIT | 13.63 | 8790776 | 261e4550bcf1dd5ad073ac39a45e1cf7a002b1852fc4ba7a5f62dbc40a782de6 |
| muan/emoji | 21d467d6b3aca82b24a6cb81cf3912990149e079 | MIT | 10.68 | 29724 | b84a07b09ecde32db7e81fa33f26c54991991a6e8d81fe7c6a711b0b94c4297e |
| doublespeakgames/adarkroom | 1fada4620b6c66bd07bf15a3f1eb8223df8bc1d7 | MPL-2.0 | 12.75 | 1212776 | 3d1da3ef511551ead603bcaf384c6ba6887100ce45d37ca5cf860f097d6b2815 |

All four at code checkpoint 253df46 compiled, signed, passed archive and signature inspection and were stored privately. Asset licensing and full runtime/feature coverage are not established.

### Cache and persistent signing identity
At e0f0fca, 2048 uncached CLI elapsed 9.89 s, subsequent cache hit 2.33 s, identical SHA-256 f37596a520b1382d376b74d62aeba4effcd1b8bd70b0ebac555bb6557a12f76c. Forced rebuild 9.11 s, different APK digest 0d24caa70414f2c7618424ccaa72c98863bd8f482bfbb3ee9515360754ac3922 but the same certificate fingerprint 703ed2805a226416b105647bce04e654d34988d5e5e7e06850860fd893256537. Cache rechecks stored checksum and APK signature; metadata includes source, configuration, toolchain, engine code and development key file identity. Trusted local storage required.

At 42517ea, actual 2048 APK was re-signed with a disposable non-debug test certificate using release_sign.sign_candidate. Certificate matched independently exported DER fingerprint, package and permissions remained unchanged, distribution approval remained false. Test key destroyed on exit. No production signing key created or published.

### Device acceptance
On an explicitly authorized disposable Android device/emulator with adb and trusted build tools:
```bash
python -m repo2app.android_smoke_cli /path/to/app.apk --serial DEVICE_SERIAL --build-tools /path/to/build-tools --authorized-disposable-device
```
The runner refuses a pre-existing package, validates digest, installs, launches, checks PID and removes the test application. Real device and app-specific functional tests remain unrun. Current runtime lacks KVM and attached devices. Modern SDK prebuilts checked include the SDK license terms; no acceptance was automated. Modern Gradle/AGP, full framework dependencies, actual device acceptance, vulnerability scanning, production isolation and public distribution remain incomplete.
