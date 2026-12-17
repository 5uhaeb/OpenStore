# Three partial conversion architectures — 2026-12-17

Experimental AI explicitly excluded from scope.

## Touch: native Android keyboard adaptation
Existing reviewed key profile extended with opt-in repeat (400ms initial delay, 80ms interval), accessible labels, cancellation and window focus-loss cleanup. A no-repeat profile stays compatible. Uses Android platform Handler and KeyEvent, not a heavyweight new library. Native compilation passed; actual simultaneous touch/long press/focus behavior still requires Android testing. Profiles are explicitly reviewed, not automatically guessed.

## Full-stack Node
New read-only plan_fullstack accepts an explicit reviewed HTTPS origin, committed server start script, optional build script, names-only environment list and frozen package-manager install commands. Separates a hosted runtime from offline static export. New build_hosted creates a pinned-origin Android WebView client with TLS error refusal, no cleartext, no JS/native bridge, no third-party cookies, no granted WebView permissions. This is a thin client, not a fully bundled app. It does not deploy or start servers automatically, migrate arbitrary state/storage, or establish device verification. Existing Render diagnostic service is the test origin (not the complete GEV application); prior HTTPS GET/POST passed, this run timed out after 20s. KVM absent; no Android emulator/device test.

Open source references: Android platform APIs; Capacitor native runtime (https://capacitorjs.com/docs/android) for future reviewed bridge integration; Express static delivery (https://expressjs.com/en/starter/static-files/) for Node backends. Neither external runtime was added as a dependency here.

## External provider adapters
Added fixed opt-in native routes for CONUS NOAA radar, point air quality, ocean wave conditions and point elevation. Source allowlist, fixed HTTPS provider destination, range checks, redirect refusal, bounded response, cache/rate limits, and JSON numeric/PNG dimension checks. New provider_contracts registry distinguishes semantic coverage, estimates vs observations, and license review. A substitute is not equivalent without separate parity evidence and actual device testing. Open-Meteo free hosted API is noncommercial; self-hosted AGPL option requires separate production review. NOAA terms/attribution also need review. Marine wave data is not live vessel traffic. No AI model, surveillance features or tracking integration added.

## Verification
303 Python tests passed, 8 subtests, zero failures after correcting a test-source escaping error. Java route generation executed in desktop JVM; exact generated URLs tested with Python HTTPS and payload validation. These are not Android native networking tests.

[
  {
    "route": "/__r2a_live/radar",
    "pass": true,
    "http": 200,
    "bytes": 24738,
    "sample": {
      "dimensions": [
        1024,
        512
      ]
    },
    "seconds": 0.51
  },
  {
    "route": "/__r2a_live/air-quality/40/-74",
    "pass": true,
    "http": 200,
    "bytes": 357,
    "sample": {
      "pm2_5": 6.7,
      "pm10": 6.9,
      "us_aqi": 26
    },
    "seconds": 0.66
  },
  {
    "route": "/__r2a_live/marine/36/-122",
    "pass": true,
    "http": 200,
    "bytes": 398,
    "sample": {
      "wave_height": 2.6,
      "wave_direction": 311,
      "wave_period": 10.0
    },
    "seconds": 0.61
  },
  {
    "route": "/__r2a_live/elevation/40/-74",
    "pass": true,
    "http": 200,
    "bytes": 19,
    "sample": [
      0.0
    ],
    "seconds": 0.1
  }
]

Signed internal fixture APK (touch + four providers): 37,544 bytes, 9.94s, SHA256 dbc27e0014c0ae4bb3427e002adbc1e9e6443b3da9284732bbee83c339c8d36e.
Signed hosted diagnostics APK: 16,933 bytes, 8.41s, SHA256 8683e51156d436e817be68bb43f906ec307e69651006fd8476225259d534da84.
Both APKs signature v1/v2/v3 and ZIP CRC passed. No physical Android install/launch, malware clearance, equivalent 10x benchmark, or release claim. Fixture provenance refers to parent engine SHA because working-tree improvements had not yet been committed. Artifacts remain temporary; fixture source preserved in examples/adapter_probe.
No paid compute or GitHub Actions. No Drive publication.
