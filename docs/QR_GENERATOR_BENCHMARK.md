# QR Generator benchmark — 2026-12-16

Engine checkpoint `b8e4228bac3417c5aa84387889555c9f4bc9437b`, Colab CPU. Upstream `https://github.com/davidshimjs/qrcodejs`, commit `04f46c6a0708418cb7b96fc563eacae0fbf77674`, MIT. Used recovered original checkout and API 35 toolchain with the V3 standard-window wrapper, target 34, min 23. No GitHub Actions or paid compute.

- Uncached source-pinned direct CLI conversion: 10.145 s; cache hit 0.998 s, identical digest.
- APK: 74,754 bytes; SHA-256 `c01c8125810ea5ab5167b29d9aa91426cc9df22dd5745a233788c1317d146c5e`.
- Package `org.openstore.demo.qrgenerator`, MainActivity, versionCode 3, versionName 3.0; no requested permissions. Debug certificate verified with APK signature schemes v1/v2/v3. ZIP integrity and local HTML/JS assets verified; upstream license retained.
- Extracted the exact packaged qrcode.js, executed its QRCode API in Node with mocked DOM/canvas, rendered the resulting QR module matrices at 10 px/module with a four-module quiet zone, decoded independently using OpenCV. Five ASCII payloads (plain text, URL, digits, punctuation and second plain-text value) all matched exactly. This does not validate actual Android WebView rendering, input events or offline runtime.
- Regression suite: 133 passed, 0 failed.
- User reports prior 2048 device test worked. QR device installation, launch and scan of actual displayed QR remain unverified; no connected Android device in this runtime. APK is an unofficial development artifact, not approved for distribution.
- Artifact staged in Colab at `/content/qr-generator-v3-debug.apk`. Private transfer to chat container failed DNS resolution. No public APK uploaded. Next: physical Android install and generate/scan a QR code in airplane mode, then test additional project types.
