# Read-only reusable adapter discovery — 2026-12-17

Implemented bounded source scanner and CLI: python -m repo2app.frameworks <source-dir> --discover-adapters. No source execution, network access or automatic edits. Identifies direct key/code comparisons and legacy numeric key maps indexed by keyCode/which, flags existing touch/pointer handlers, heuristic backend signals, environment variable names and external HTTPS host references with reviewed provider candidates. The scanner deliberately produces review-required proposals rather than equivalent functionality or automatic deployment. Coverage is bounded eligible text files only; regex heuristics can miss dynamic expressions, aliases, comments, generated code, native inputs and runtime URLs or report false positives; host mapping is ambiguous and requires data semantics, coverage, license and device validation. Never pass untrusted scan output directly to executable commands. No secret values or URL query strings collected. No AI added.

Actual Colab T4 runtime regression: 310 passed, 8 subtests, 0 failed in 6.42s. Real pinned 2048 initially returned zero key candidates because it uses numeric map[event.which]; generalized legacy map discovery now returns 13 keyboard candidates and one existing swipe-handler file. Do not overlay touch controls automatically. Full-stack benchmark scan returned 49 backend indicator files, 117 environment names, 387 external hostname references and six reviewed provider candidates. These are not required credential counts or working integrations.

Exact measured corpus:
```json
[
  {
    "name": "gev",
    "sha": "27a4f9cbb2bd566e20a5208617829cdb722d513f",
    "seconds": 5.204,
    "files": 2287,
    "complete_scan": true,
    "keys": [
      "0",
      "DPAD_DOWN",
      "DPAD_LEFT",
      "DPAD_RIGHT",
      "DPAD_UP",
      "ENTER",
      "ESCAPE",
      "K",
      "SPACE",
      "TAB"
    ],
    "backend_indicators": 49,
    "touch_indicators": 51,
    "environment_name_count": 117,
    "external_hosts": 387,
    "reviewed_provider_candidates": [
      "air-quality-preview",
      "elevation-preview",
      "noaa-clouds",
      "noaa-radar",
      "usgs",
      "weather-preview"
    ]
  },
  {
    "name": "2048",
    "sha": "478b6ec346e3787f589e4af751378d06ded4cbbc",
    "seconds": 0.006,
    "files": 11,
    "complete_scan": true,
    "keys": [
      "A",
      "D",
      "DPAD_DOWN",
      "DPAD_LEFT",
      "DPAD_RIGHT",
      "DPAD_UP",
      "H",
      "J",
      "K",
      "L",
      "R",
      "S",
      "W"
    ],
    "backend_indicators": 0,
    "touch_indicators": 1,
    "environment_name_count": 0,
    "external_hosts": 1,
    "reviewed_provider_candidates": []
  }
]
```

No Android runtime test, arbitrary automatic API replacement, automatic hosting, equivalent 10x optimization or production release demonstrated. Colab GPU has no /dev/kvm, adb or QEMU installed; device verification remains open. No paid resources or GitHub Actions used. No Drive upload.
