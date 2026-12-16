# Repo2App build worker — operator guide

See [dedicated Gradle builder](ISOLATED_GRADLE.md) for the bundled Dockerfile.android and required explicit SDK license acceptance. The worker fetches the exact source SHA inside a restricted container, runs static toolchain preflight, selects JDK and executes the module assembleDebug task. Existing custom images must include /opt/openstore/container_preflight.py and toolchain.py. Use repo2app.android_cli for integrated inspection, queue and private storage. Do not expose this operator CLI to public requests.

Docker resource limits, read-only root, reduced capabilities and isolated output mount are defense in depth, not sufficient for public untrusted builds. Dedicated disposable hosts, controlled egress, stronger isolation, source/dependency review, runtime verification and signing governance remain necessary. No arbitrary source conversion guarantee.
