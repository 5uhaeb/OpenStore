# Fresh Colab browser validation — 2026-12-17

A new, disposable free Colab CPU notebook was created after browser sign-in. The API connector remained unauthorized, so execution used the notebook UI. Two CPUs, 12.67 GB RAM, 107.6 GiB free disk, no KVM.

- Engine pinned at 482fe1533b5eb98594e06b8280e64c06ceb92bfd; upstream pinned at 27a4f9cbb2bd566e20a5208617829cdb722d513f.
- Node v24.14.0 archive verified against the official SHA-256 list; npm ci --ignore-scripts --no-audit --no-fund added 242 packages in 15.95 s. Two transitive dependencies warned about minimum Node versions, as in the prior checkpoint. Vite build succeeded in 18.13 s (14.28 s Vite timing). All 1605 dist files, 106874781 bytes, tracked original source unchanged.
- Google Android SDK catalog verified SHA-1: platform-35-ext15_r01.zip (ce757091f933b7ac646bf197ce8957cc73b95614), build-tools_r35_linux.zip (2cfaa0bbb2336e9ec18ed3ecea84fa2e2af607bc). Platform tools r37.0.4, emulator 37.4.4.0, API35 x86_64 default r02 verified against prior pinned checksums. R8 8.3.8 verified SHA-256.
- Offline development APK compiled and signed in 58.12 s while emulator was starting. Size 52001394 bytes; SHA256 ab529f14519190c1887dd6911db69f534908507e3958aec7f562fa665214f6ed. Package org.openstore.test.gevoffline, target34, min23, zero manifest permissions, signature v1/v2/v3 verified; all 1605 logical assets verified. Debug certificate only; no distribution approval. Full stack backend not included.
- Emulator process started, 2 guest CPUs, 2560 MB, 480x800, software TCG, swiftshader_indirect, no boot animation, no snapshot, no Vulkan. First bounded readiness check: ADB not online, zero consecutive passes. The notebook queued additional 30-second readiness windows with explicit boot/service checks; installation is blocked until two consecutive passes.
- No claim of Android install/launch/functional acceptance in this checkpoint. No experimental AI, private/live tracking integrations, GitHub Actions, paid compute or public APK upload.

Previous full suite and browser/environmental validation results are retained in earlier checkpoints. This checkpoint attests to the fresh source and APK build only.

## Concurrent full regression and boot follow-up

The complete engine suite ran in the same fresh Colab CPU runtime, sanitized environment, lower process priority while the emulator booted. Exact observed pytest summary: 323 passed, 8 subtests passed in 20.77s; zero failures. This supersedes the incomplete local 133-test follow-up. No code changes since engine checkpoint 482fe1533b5eb98594e06b8280e64c06ceb92bfd.

At 3m40s emulator uptime, QEMU remained alive, approximately 90.4% CPU and 14.9% RAM; ADB device offline. Six 30-second boot checks withheld installation. One ADB reconnect offline operation was attempted on the disposable emulator, with no immediate online device. The notebook remains running its bounded readiness/conditional installation test; no install, launch or rendering observed yet.

## Extended readiness follow-up

The first notebook install/launch attempt terminated at its 12-minute boot gate: all 24 windows reported not ready (first 7 ADB offline; subsequent boot incomplete or property-probe timeout); the assertion explicitly stopped before installation. During the run ADB came online, and Zygote/system_server were present, while Android package and activity services were initially not found.

On reopening the same notebook, the runtime remained connected, the existing APK remained on disk, and the same emulator process was alive at 43:09 elapsed, 100% CPU and 26.6% memory. ADB reported a device, both package and activity services were now found, but sys.boot_completed remained empty. This is evidence of slow software-emulator initialization, not application launch failure. Acceptance remains blocked until a completed boot and responsive service gate is observed; no install/launch may be labelled verified before then. Reuse existing APK and emulator rather than rebuild just because the guest is slow. Use a KVM-enabled test runner or a physical test device for reliable runtime validation when available.

A subsequent 45-second bounded query returned exit 0, produced package-list rows, confirmed the activity service, and reported boot animation stopped. The boot-completed property was still empty. A second run of the same gated installation cell started on the existing runtime and APK, with its first 30-second window reporting boot-property probe timeout. The result remains pending; do not treat this as installation or launch evidence. The original 24-window outcome is retained above.
