"""Capacitor wrapper planning. Produces a plan (argv lists, no shell); execution
happens only on a disposable host via the worker. Refuses what it cannot honestly wrap."""
from __future__ import annotations

import re

from .core import RepoError
from .web_analyze import analyze_package

CAPACITOR_VERSION = "6"  # pinned major; the worker installs @capacitor/*@^6 (MIT)


def community_app_id(owner: str, repo: str) -> str:
    """Reverse-DNS id under OpenStore's namespace so it cannot collide with or impersonate the
    upstream's official application id."""
    def seg(s):
        s = re.sub(r"[^a-z0-9]", "", s.lower()) or "app"
        return s if s[0].isalpha() else "a" + s
    return f"community.openstore.{seg(owner)}.{seg(repo)}"


def plan_wrap(owner: str, repo: str, commit: str, pkg: dict, paths=frozenset()) -> dict:
    a = analyze_package(pkg, paths)
    if a["has_capacitor"]:
        return plan_existing(owner, repo, commit, a, paths)
    if a["classification"] != "static-frontend":
        raise RepoError("Not convertible by wrapping: " + ("; ".join(a["reasons"]) or "unrecognised web project"))
    web_dir = a["output_dir_guess"]
    if not web_dir:
        raise RepoError("Cannot determine the web build output directory.")
    app_id = community_app_id(owner, repo)
    install = ["npm", "ci", "--no-audit", "--no-fund"] if a["lockfile"] == "package-lock.json" \
        else ["npm", "install", "--no-audit", "--no-fund"]
    steps = [install]
    if a["build_script"]:
        steps.append(["npm", "run", "build"])
    steps += [
        ["npm", "install", "--no-save", f"@capacitor/core@^{CAPACITOR_VERSION}",
         f"@capacitor/cli@^{CAPACITOR_VERSION}", f"@capacitor/android@^{CAPACITOR_VERSION}"],
        ["npx", "cap", "init", f"{repo} (community build)", app_id, "--web-dir", web_dir],
        ["npx", "cap", "add", "android"],
        ["npx", "cap", "sync", "android"],
    ]
    return {"route": "capacitor-wrap", "repository": f"{owner}/{repo}", "commit": commit,
            "app_id": app_id, "web_dir": web_dir, "framework": a["framework"], "steps": steps,
            "gradle_dir": "android", "gradle_task": ":app:assembleDebug", "analysis": a,
            "warning": "Community wrapper build; not an official release. Web behaviour in a WebView "
                       "is NOT verified until smoke-tested."}


def plan_existing(owner, repo, commit, a, paths):
    if not any(p.startswith("android/") for p in paths) and paths:
        raise RepoError("Capacitor project has no committed android/ platform; wrap route required.")
    steps = [["npm", "ci", "--no-audit", "--no-fund"]]
    if a["build_script"]:
        steps.append(["npm", "run", "build"])
    steps.append(["npx", "cap", "sync", "android"])
    return {"route": "capacitor-existing", "repository": f"{owner}/{repo}", "commit": commit,
            "steps": steps, "gradle_dir": "android", "gradle_task": ":app:assembleDebug", "analysis": a,
            "warning": "Uses the project's own Capacitor configuration and application id."}
