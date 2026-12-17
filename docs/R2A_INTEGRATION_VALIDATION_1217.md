# R2A integration validation follow-up — 2026-12-17

307 regression tests passed, eight subtests, zero failures, 9.93 seconds in Colab CPU. New local TLS integration test uses a clean pinned Git fixture, npm ci with lockfile and lifecycle disabled, actual Node build/start, curl hostname and TLS verification with a temporary fixture certificate, GET HTML and POST JSON with source commit round trip, and execute_plan hosted evidence gate. Local-only fixture is not a remote deployment nor device test.

Render independent HTTPS GET /healthz and POST /api/echo both HTTP 200, ready/ok true, 0.24 s total after earlier cold-start timeout. Original private backend reran 9/9 diagnostics, including NOAA radar and clouds, cyclone feed, 38 fire perimeters, expected FIRMS missing key, NASA FIRMS 78,437 detections, NWS 532 warnings, and invalid API rejection. Diagnostics only, not a published GEV client. Free service, auto-deploy off.

Kaggle GPU notebook version 1 was submitted, last verified QUEUED; no GPU allocation or output yet. Exact-commit fetch recipe corrected in prior commit 9436dea; corrected notebook version could not be resubmitted through the available authenticated connection. No GPU pass, native device pass, or 10x size claim. No paid resources or GitHub Actions. AI excluded. User release remains withheld.
