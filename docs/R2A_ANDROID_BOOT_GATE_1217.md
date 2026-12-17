# Android device boot-readiness and smoke gate — 2026-12-17

## Failure observed on previous Colab run

The Android 15 TCG emulator exposed ADB and some services before Android had
completed boot. Installing the already signed 52,001,394-byte GEV offline
development APK during this state failed inside Android's StorageManagerService
(PackageManagerInternal null). That is not evidence of an application defect.

## Reusable correction

`repo2app.device_test.wait_for_ready` checks, without mutating the device:

1. Selected serial reports ADB device state.
2. Android reports `sys.boot_completed=1`.
3. The package manager responds with the exact platform package `package:android`.
4. Activity service reports found.

Two consecutive successful passes are required. Transient probe failures and
timeouts are retried within a monotonic overall timeout. Individual probes are
bounded. No install is attempted on an unready device. Existing apps are not
overwritten. The smoke command verifies the APK digest, then installs, launches,
checks its process, and removes the successfully installed test app. Installation
gets up to 240 seconds for larger APKs. Functional parity is not implied.

After provisioning an authorized disposable emulator, use the existing signed
APK (or rebuild it from the pinned source in the previous checkpoint):

```sh
python -m repo2app.android_smoke_cli /path/to/reviewed-debug.apk \
  --serial emulator-5554 --build-tools "$ANDROID_HOME/build-tools/35.0.0" \
  --boot-timeout 1800 --authorized-disposable-device
```

The smoke test uninstalls upon completion. A separate authorized fresh install is
necessary for visual or interaction testing. On a non-KVM host, software TCG
emulation is unsupported and slow; prefer KVM on an authorized test machine when
available. Without KVM, use a host-sized guest CPU count, no boot animation,
no snapshot, no window, and a supported software renderer. Do not install until
the gate passes. Official references:

- https://developer.android.com/studio/run/emulator-commandline
- https://developer.android.com/studio/run/emulator-acceleration

## Verified in this follow-up

Pinned parent: 2c6bd58919b801626d757b674592fdd8bb302934.
Nine targeted mocked-device tests passed; 133 runnable unittest cases passed,
including those nine, with zero failures and zero errors. Seventeen additional
modules could not import on the local workspace (pytest and app entrypoint
unavailable); the full pytest suite was not run. No real Android test was run
during this follow-up. Build-ready offline APK had been produced on the prior
Colab runtime, but its actual current availability is unknown.

Colab connector required fresh authorization and its browser fallback was signed
out. Local Kaggle API and Google SDK endpoints were unreachable;
the temporary user-supplied credential was not sent or stored. No GitHub Actions
or paid compute used.

Remaining GEV acceptance: boot a responsive modern Android emulator/device,
install and launch the same artifact or its fresh rebuild, capture visual
rendering and verify interactions and safe environmental functionality against
the browser control. Live tracking, private data, credentials, or experimental
AI integrations are outside this offline probe. The original full-stack
backend is not included. No public release or universal 10x reduction claim.
