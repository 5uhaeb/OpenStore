"""Android-only framework integration; execution requires a caller-owned worker."""
from pathlib import Path
from .frameworks.api import detect, plan
from .frameworks.source import validate_source
from .frameworks.runner import execute_plan
from .frameworks.contracts import BuildPlan, Issue
from .web_android import build_web
from .apk_inspect import inspect_apk
from .core import RepoError

DEFERRED = {"flutter", "react-native", "expo", "capacitor", "cordova"}


def plan_android_checkout(root, repository, commit, license_id, framework=None, **options):
    source = validate_source(root, repository, commit, license_id)
    candidates = detect(root)
    selected = framework or (candidates[0] if candidates else None)
    if selected in DEFERRED or (candidates and candidates[0] in DEFERRED):
        return BuildPlan(selected or candidates[0], "cross", status="blocked", issues=(Issue("cross-platform-deferred", "Cross-platform builds are disabled for the Android alpha."),))
    return plan(root, selected, **options)


def build_android_checkout(root, repository, commit, license_id, worker, *, authorized=False,
                           framework=None, options=None, output, platform, r8, tools,
                           package, name, key_root, target_sdk=34, version_code=1):
    if not authorized:
        raise RepoError("Explicit reviewed-source authorization required")
    root = Path(root).resolve()
    output = Path(output).resolve()
    if output.is_relative_to(root) or output.exists():
        raise RepoError("Output must be a new file outside the source checkout")
    build = plan_android_checkout(root, repository, commit, license_id, framework, **(options or {}))
    if build.status != "ready":
        return {"status": "blocked", "plan": build.to_dict(), "runtime_verified": False}
    def pack(web_root, source):
        build_web(root, output, platform, r8, tools, repository, commit, license_id,
                  package, name, authorized=True, key_root=key_root,
                  web_root=web_root.relative_to(root).as_posix(), target_sdk=target_sdk,
                  version_code=version_code)
        return output
    def inspect(apk):
        return inspect_apk(apk, tools)
    result = execute_plan(root, build, repository, commit, license_id, worker,
                          web_packager=pack, apk_inspector=inspect)
    if result.get("status") == "verified-apk-runtime-unverified" and build.kind != "web":
        import shutil
        from .frameworks.runner import _artifact
        apk = _artifact(root, build.artifact_globs)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("xb") as dest, apk.open("rb") as src:
            shutil.copyfileobj(src, dest)
    if result.get("status") == "verified-apk-runtime-unverified":
        result["output"] = str(output)
    return result
