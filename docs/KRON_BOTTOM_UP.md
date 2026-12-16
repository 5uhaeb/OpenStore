# KRON bottom-up workstream

Separate from Claude's native compilation work. Starting scope: artifact storage, archive validation, provenance, verification gates and durable build orchestration.

Artifact storage is content-addressed by SHA-256. ZIP archive validation rejects unsafe paths, duplicate entries, symlinks, encrypted entries and oversized expanded archives. Archive validation alone is not APK signature validation, malware analysis, installation testing or distribution approval. Private storage must be protected by the host. No public download endpoint is enabled.

Next: review Claude's APK inspector exit-code handling; integrate signature checks and a durable job state machine after coordinated merge. No GitHub Actions.
