"""Unified, conservative Android entry point for reviewed GitHub sources.

Only direct Java and browser-ready static web builds execute here. Framework
projects that need scripts/SDKs are reported as blocked, not silently wrapped.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path, PurePosixPath
from zipfile import BadZipFile

import requests

from repo2app.core import HEX_SHA, REDISTRIBUTABLE, RepoError, _json, _tree_paths, parse_repo_url
from repo2app.platforms import route_for_paths
from repo2app.direct_cli import convert
from repo2app.mobile_review import review_apk


def plan_paths(paths, web_root=None):
    paths = set(paths)
    routes = route_for_paths(paths)
    frameworks = [r["framework"] for r in routes]
    native = {"Android Gradle", "Capacitor", "Flutter", "Expo", "React Native", "Tauri", "Electron"}
    if web_root is not None:
        if web_root != "." and any(not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", x)
                                   for x in web_root.split("/")):
            raise RepoError("Unsafe web root")
        prefix = "" if web_root == "." else web_root + "/"
        if prefix + "index.html" not in paths:
            raise RepoError("Selected root has no index.html")
        if prefix + "package.json" in paths or (web_root == "." and native.intersection(frameworks)):
            raise RepoError("Selected root requires a framework build; choose reviewed compiled output")
        return {"status": "direct", "route": "android-web", "web_root": web_root,
                "frameworks": frameworks}
    if native.intersection(frameworks):
        return {"status": "needs-isolated-framework-build", "frameworks": frameworks}
    if "AndroidManifest.xml" in paths and any(x.startswith("src/") and x.endswith(".java") for x in paths):
        if not paths.intersection({"build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"}):
            return {"status": "direct", "route": "android-java", "frameworks": frameworks}
    if "index.html" in paths and "package.json" not in paths:
        return {"status": "direct", "route": "android-web", "web_root": ".", "frameworks": frameworks}
    candidates = sorted(str(PurePosixPath(x).parent) for x in paths
                        if x.endswith("/index.html") and not any(part.startswith(".") or part == "node_modules"
                        for part in PurePosixPath(x).parts))
    return {"status": "review-web-root-or-build", "frameworks": frameworks,
            "candidate_roots": candidates[:30], "candidate_count": len(candidates)}


def plan(repository, commit, license_id, web_root=None, session=None):
    owner, name = parse_repo_url(repository)
    if not HEX_SHA.fullmatch(commit) or license_id not in REDISTRIBUTABLE:
        raise RepoError("Reviewed commit and license required")
    session = session or requests.Session()
    tree = _json(session, f"/repos/{owner}/{name}/git/trees/{commit}?recursive=1")
    if tree.get("truncated") or any(e.get("mode") in {"120000", "160000"} for e in tree.get("tree", [])):
        raise RepoError("Truncated trees, symlinks and submodules require review")
    result = plan_paths(_tree_paths(tree), web_root)
    result.update(repository=repository, commit=commit, license=license_id)
    return result


def default_package(repository):
    owner, name = parse_repo_url(repository)
    return "org.openstore.r2a.p" + hashlib.sha256(f"{owner.lower()}/{name.lower()}".encode()).hexdigest()[:24]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["plan", "build"])
    p.add_argument("repository")
    p.add_argument("--commit", required=True)
    p.add_argument("--license", required=True)
    p.add_argument("--web-root")
    p.add_argument("--touch-controls", help="Reviewed JSON button mapping for direct web builds")
    p.add_argument("--checkout", help="Pinned local checkout for detailed framework planning")
    p.add_argument("--framework", help="Optional explicit Android framework for checkout planning")
    p.add_argument("--workdir", default="./r2a-work")
    p.add_argument("--platform")
    p.add_argument("--r8")
    p.add_argument("--tools")
    p.add_argument("--package")
    p.add_argument("--name")
    p.add_argument("--authorized", action="store_true")
    p.add_argument("--target-sdk", type=int, default=34)
    p.add_argument("--version-code", type=int, default=1)
    a = p.parse_args(argv)
    try:
        if a.command == "build" and not (a.authorized and a.platform and a.r8 and a.tools):
            raise RepoError("Build requires --authorized, --platform, --r8 and --tools")
        if a.touch_controls and (a.command != "build" or a.checkout):
            raise RepoError("Touch controls are supported for direct web builds only")
        if a.checkout:
            if a.command != "plan" or a.web_root is not None:
                raise RepoError("Checkout planning is read-only; framework builds require a caller-owned Worker via build_android_checkout")
            from repo2app.android_alpha import plan_android_checkout
            result = plan_android_checkout(a.checkout, a.repository, a.commit, a.license, a.framework).to_dict()
            print(json.dumps(result, indent=2))
            return 0 if result["status"] == "ready" else 3
        if a.framework:
            raise RepoError("--framework requires --checkout")
        result = plan(a.repository, a.commit, a.license, a.web_root)
        if a.command == "build" and result["status"] == "direct":
            route = result["route"]
            extra = {}
            if a.touch_controls:
                from repo2app.touch_controls import normalize_controls
                if route != "android-web": raise RepoError("Touch controls require web route")
                path = Path(a.touch_controls)
                if path.stat().st_size > 4096: raise RepoError("Touch profile exceeds limit")
                extra["touch_controls"] = normalize_controls(json.loads(path.read_text()))
            result = convert(a.repository, a.commit, a.license, result["route"], a.workdir,
                             a.platform, a.r8, a.tools, authorized=True,
                             package=a.package or default_package(a.repository),
                             name=a.name or parse_repo_url(a.repository)[1],
                             web_root=result.get("web_root", "."), target_sdk=a.target_sdk,
                             version_code=a.version_code, **extra)
            if route == "android-web":
                try:
                    result["mobile_review"] = review_apk(Path(a.workdir)/"artifacts"/result["artifact"]["sha256"])
                except (OSError, ValueError, BadZipFile):
                    result["mobile_review"] = {"status":"review-unavailable","flags":["manual-review-required"]}
        print(json.dumps(result, indent=2))
        return 3 if a.command == "build" and "artifact" not in result else 0
    except (ValueError, OSError, requests.RequestException) as exc:
        print(f"R2A: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
