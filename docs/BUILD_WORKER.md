# Repo2App build worker · operator guide

`python -m repo2app.cli inspect ...` detects likely Gradle Android projects without executing source.

`python -m repo2app.cli plan ...` produces a Gradle task using a repository SHA pinned at inspection time (CLI currently re-inspects before running). An inspected project is not guaranteed to compile.

## Build execution

A dedicated operator can use `python -m repo2app.cli build ... --image openstore-android-builder:local --i-understand-untrusted-code`. The Docker image is **not bundled**. It must contain git, JDK, an Android SDK matching the repository, Gradle dependencies and an unprivileged user. The operator, not OpenStore, must accept SDK licenses.

The script fetches and checks out an immutable SHA *inside the container*, executes the module's `assembleDebug` task and copies APKs into `./dist`. No GitHub Actions minutes are consumed.

**Security boundary:** Docker resource limits, no extra Linux capabilities, no-new-privileges, read-only image, restricted mounts, bounded execution time. This is NOT sufficient to claim secure untrusted code execution. The container has network access to resolve dependencies; do not mount credentials, caches with secrets, host home directories or the Docker socket. Stronger isolation (ephemeral VM/microVM, network egress allowlists, dependency proxy, separate signing service) is required before accepting public jobs.

**Blockers before release:** obtain author/license permission where required; independently verify source and artifacts; supply reproducible-build reports; signing and update key policy; integrate malware/permissions scanners; moderation and abusive build quotas; hardware Android install tests; account authentication and user consent.

**No Android magic:** repositories with no Android app code cannot be instantly converted into native Android apps. Those require an explicit porting project.
