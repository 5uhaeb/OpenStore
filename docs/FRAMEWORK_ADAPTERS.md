# Framework adapter integration

Experimental worker-facing adapters on `research/codex-android-frameworks`, based on
`1f9a17819ee8c60db7ccb3614137704183c5cdfc`. KRON's entry point, WebView builder,
signing, cache and inspection modules are unchanged. A `ready` plan is **not** a
successful conversion or permission to execute untrusted code.

## Interface

```python
from repo2app.frameworks.api import detect, plan
from repo2app.frameworks.runner import Worker, CommandResult, execute_plan

candidates = detect(checkout)
build = plan(checkout, framework=candidates[0])
print(build.to_dict())
```

Read-only CLI: `python -m repo2app.frameworks CHECKOUT [--framework vite]`.
It emits JSON and exits 2 for blocked/unsupported input. No scripts run during
discovery. Direct entry points allow explicit selection:

- `web.plan_web(root, framework=None, workspace=None, env_names=())`
- `native.plan_native(root, module=None, distribution_sha256=None, wrapper_jar_sha256=None)`
- `cross_platform.plan_cross(root, framework=None)`

`BuildPlan` contains bounded `Command(argv, cwd, timeout)` objects, relative output
directories/APK globs, requirements, metadata, and structured `Issue` objects.
Web plans cover React, Vue, Angular, Svelte/SvelteKit, Vite, PWA and conservative
static exports. Native plans identify application modules, Java/Kotlin, Gradle
DSLs, catalogs, SDK and JDK ranges. Cross plans require existing Android targets;
managed Expo/prebuild and migrations are deliberately blocked.

## Worker contract

Pass `Worker(execute=callback, isolated=True, credential_free=True,
environment=clean_allowlisted_environment)` to `execute_plan(...)`. The callback
receives `(argv, absolute_cwd, environment, timeout)` and returns
`CommandResult(returncode, bounded_log, stop_reason)`. The worker must enforce
timeout/resource/network policy and kill descendant processes, not just the
launcher. This module cannot establish isolation from a Boolean: these fields
are backend/operator attestations. For a non-isolated test worker only, supply
`reviewed_commit=EXACT_SHA` after reviewing that public project's scripts and
configuration. Use a clean checkout, isolated HOME/caches, no tokens or signing
credentials, no writable host mounts. Do not use this exception for arbitrary
user submissions.

`execute_plan(root, build, repository, commit, license_id, worker,
apk_inspector=..., web_packager=..., max_recoveries=1)` verifies Git origin, exact
SHA, clean tracked source, license text/digest and unsafe paths. License evidence
is a preflight, not legal approval; dependencies still need their own review.
Root license detection is conservative; monorepo subprojects need a separately
reviewed source-root integration. Local secret files and stale outputs are
rejected. Lifecycle scripts are disabled for locked JS installs; explicitly
invoked application build scripts still execute and require the worker boundary.
Build scripts and downloaded dependencies retain their upstream trust risks.

Native external checksum arguments do not mutate upstream wrapper files. If an
upstream distribution checksum is absent, the worker must independently verify
the exact distribution bytes before invocation and attest that SHA256 in
`Worker.verified_distributions`. Metadata alone is not enforcement. Never replace
an existing upstream checksum or accept a mismatched wrapper JAR.

Reuse KRON's APIs through callbacks:

- `web_packager(web_root: Path, source_review: SourceReview) -> apk_path` calls
  existing `web_android.build_web` with reviewed relative assets/output.
- `apk_inspector(apk_path) -> dict` calls existing `apk_inspect.inspect_apk` with
  worker SDK build tools. Without it the result is only `built-unverified`.

Reports record source/license evidence, timing, bounded command tails, APK bytes
and SHA256, signature inspection, activity, permissions and failure reasons.
`runtime_verified` always remains false: install/launch/device interaction requires
separate evidence. Web compilation without a packager is explicitly
`compiled-web-unpackaged`.

Recovery classifies SDK/JDK/environment/output issues and dependency/lockfile/tool
version conflicts. At most two retries are allowed (default one); an explicit
worker `recover(recovery, environment)` must authorize environmental changes.
No dependency force flags, license acceptance bypass, source rewrites, or guessed
environment values. Conflicts and unknown failures stop with evidence.

## Verification scope

Dedicated tests: `tests/test_framework_{web,native,cross,runner}.py`.
Real benchmark records are separate from synthetic unit fixtures. See accompanying
`FRAMEWORK_*BENCHMARK*.json` for exact public repository SHAs and outcomes.
Not every framework has demonstrated compilation, APK signing or runtime testing;
the requested per-framework definition of done remains open wherever records say
blocked/unverified. Do not advertise those frameworks as proven converters.
