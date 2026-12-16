# Android-only alpha checkpoint

This is a private device-test stage, not an unrestricted public build service. Cross-platform adapters remain present but are disabled in the Android alpha bridge. The existing direct static and Java CLI paths are unchanged.

## Framework integration

`python r2a.py plan REPOSITORY --commit SHA --license SPDX --checkout CLEAN_CHECKOUT [--framework NAME]` provides detailed, pinned local framework planning. Framework builds use `repo2app.android_alpha.build_android_checkout` with an explicitly authorized, caller-owned Worker, verified toolchain, new output path and signing configuration. The bridge uses the existing runner, WebView packager and APK inspector. No default host shell execution is enabled. The safe isolated execution backend and CLI worker connection remain required for unattended builds.

The recovery classifier recognizes the exact JdkImageTransform/jmod/Cgroup module-version failure. An operator-approved resource-bounded worker may apply `JAVA_TOOL_OPTIONS=-XX:-UseContainerSupport`; it must not be blindly applied to arbitrary environments. No upstream project edits were needed for the manual Tip Time retry (74.51 seconds, 9,495,778 bytes, SHA256 840cbf5476b75e925be2361f3ea7e52a5ecfb707d53fedcff67b94bd13e98113). Original source commit b029b3dd10da273099d21d5e214d1350afb43c16. APK integrity, launcher and v2 debug signature verified; physical execution pending.

## Verification

272 tests and 8 subtests passed on Colab. Six existing development APKs (QR, Memory, Pong, Notes, Calculator, Tip Time) were independently inspected and CRC checked and assembled with source manifests, licenses and testing instructions. These are unofficial debug builds, not a new full-engine end-to-end run. Pong keyboard controls and calculator external CSS are known limitations. The private test pack SHA256 is 2ed4a9550f64820e689a07fc0b8d3fb52a6ad4211859de28726fa827b71ddfec. No device-runtime or malware-safety claim is made. Kaggle was used for private artifact delivery; builds and tests reused Colab. Public release, production signing, unattended isolated workers, native Java/Gradle and additional web framework benchmarks remain open.
