# F-Droid integration audit — 2026-12-16

Reviewed fdroidserver GitHub mirror master (4fec67d28e7a2517f1ee594181ec5635bd809273), canonical https://gitlab.com/fdroid/fdroidserver. AGPL-3.0-or-later source headers; OpenStore is MIT. Prefer a separately deployed, unmodified upstream CLI/service with license obligations reviewed; do not copy F-Droid implementation into MIT-only files or assume a process boundary alone settles licensing.

## Findings from source
- metadata.py: App and Build structures; version-specific source revision, subdir, Gradle flavors, source libs, NDK, pre/post-build scripts, scanning exceptions, and output selection.
- build.py: source preparation, cleaning, source scan, source archive, build, output checks; build_server delegates to builder VM. Existing build recipes may contain privileged commands and are not safe to execute automatically.
- scanner.py: scans source and APK classes for policy violations, including non-free libraries; debug/test-only policy and extra signing-block checks. Not a comprehensive malware verdict.
- publish.py: application signing identity, key generation and fingerprint tracking.
- verify.py and common.verify_apks: upstream/rebuilt artifact comparison. index.py and checkupdates.py are further candidates, not inspected in detail.

## Live recipe samples from canonical fdroiddata
Fetched and parsed three YAML files in Colab, without executing recipe commands. Snapshot on 2026-12-16, upstream master mutable; pin a metadata commit before building.

| App | Build entries (including historical/disabled) | Example version | Commit | Recipe notes |
|---|---:|---|---|---|
| org.schabi.newpipe | 127 | 0.29.3 / 1017 | 8e15d04efea1285839c9e1f9fcd0792d8476770b | app subdir, Gradle default, JDK 17 setup, removes doc/tests |
| org.fdroid.fdroid | 253 | 2.0.3 / 2000053 | 522dd82fa60ac52b31cccf9a457707477a3ce238 | app subdir, submodules, full/default Gradle flavors, scan deletions |
| com.simplemobiletools.calculator | 43 | 5.12.0 / 61 | 7ab1a8da5f56056883a5b5d4c4dfc38ec843de06 | app subdir, fdroid flavor, JDK 17 setup |

Sources: https://gitlab.com/fdroid/fdroiddata/-/tree/master/metadata ; https://f-droid.org/docs/Build_Metadata_Reference/ ; https://f-droid.org/docs/Build_Server_Setup/ ; https://f-droid.org/docs/Reproducible_Builds/

## Recommended integration sequence
1. Read-only recipe lookup by canonical source URL and exact source commit. Keep metadata provenance, disabled-build flags, license and recipe version. Treat all commands as untrusted data. Require a reviewed pinned recipe.
2. External fdroidserver build adapter on a dedicated disposable host with authorized SDK, resource limits, fresh build environments and restricted credentials. Do not execute sudo or arbitrary recipe scripts in Colab/shared hosts.
3. Use separate F-Droid scanner CLI as a policy layer alongside existing OSV and Androguard. Report unknowns, do not auto-approve.
4. Verify reproducibility with upstream signatures when feasible; keep signing isolated and private.
5. Optionally publish a signed F-Droid-compatible repository, distinct from OpenStore's public release approval. Keep existing durable queue and private content-addressed store.

## Blockers not removed by F-Droid
Modern SDK provisioning/terms; actual isolated host (Colab lacks Docker and usable user namespaces); real Android runtime; arbitrary non-F-Droid repository support; production security review. No F-Droid package installed, no recipe executed, no F-Droid build performed in this audit. Existing 95-test checkpoint 20296f6 unchanged.
