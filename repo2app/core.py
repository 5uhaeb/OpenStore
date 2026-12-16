"""GitHub metadata, source inspection and safe build planning. No code execution here."""
from __future__ import annotations

import re
from .platforms import route_for_paths
from urllib.parse import urlparse
import requests

API = "https://api.github.com"
PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
HEX_SHA = re.compile(r"^[a-f0-9]{40}$")
# This is a preliminary review filter, not proof of permission to redistribute.
REDISTRIBUTABLE = {
    "MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause",
    "CC0-1.0", "ISC", "MPL-2.0", "GPL-2.0", "GPL-3.0",
    "GPL-2.0-only", "GPL-3.0-only", "GPL-2.0-or-later",
    "GPL-3.0-or-later", "LGPL-2.1", "LGPL-3.0",
    "AGPL-3.0", "AGPL-3.0-or-later", "Unlicense",
}
USER_AGENT = "OpenStore-Repo2App/0.1"


class RepoError(ValueError):
    pass


def parse_repo_url(value: str) -> tuple[str, str]:
    """Accept *only* two-segment github.com repository links to avoid SSRF."""
    if not isinstance(value, str) or len(value) > 300:
        raise RepoError("A short GitHub repository URL is required.")
    u = urlparse(value.strip())
    if (u.scheme != "https" or u.hostname != "github.com"
            or u.port is not None or u.username or u.password or u.query or u.fragment):
        raise RepoError("Use https://github.com/owner/repository")
    parts = u.path.strip("/").split("/")
    if len(parts) != 2 or not all(PATTERN.fullmatch(p) for p in parts):
        raise RepoError("Provide a repository URL, not a file or branch URL.")
    owner, repo = parts
    repo = repo.removesuffix(".git")
    if not repo or owner in {".", ".."} or repo in {".", ".."}:
        raise RepoError("Invalid GitHub repository path.")
    return owner, repo


def _json(session, route: str):
    response = session.get(
        API + route, timeout=12,
        headers={"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT},
    )
    if response.status_code == 404:
        raise RepoError("Repository, release or source tree not found.")
    if response.status_code in (403, 429):
        raise RepoError("GitHub API limit reached. Try again or configure GITHUB_TOKEN.")
    response.raise_for_status()
    return response.json()


def _tree_paths(tree: dict) -> set[str]:
    return {
        entry["path"]
        for entry in tree.get("tree", [])
        if entry.get("type") == "blob" and isinstance(entry.get("path"), str)
    }


def detect_android(paths: set[str]) -> dict:
    """Conservative project detection: never assert that arbitrary code is buildable."""
    android_modules = sorted({
        path.rsplit("/", 1)[0]
        for path in paths
        if path.endswith(("/build.gradle", "/build.gradle.kts"))
        and "/" in path
    })
    candidates = [p for p in android_modules if (
        f"{p}/src/main/AndroidManifest.xml" in paths
        or f"{p}/src/main/AndroidManifest.xml" in {x for x in paths if x.startswith(p + "/")}
    )]
    root_gradle = ("settings.gradle" in paths or "settings.gradle.kts" in paths)
    kind = "gradle-android" if root_gradle and candidates else "unsupported"
    return {"kind": kind, "modules": candidates, "gradle_wrapper": "gradlew" in paths}


def inspect(url: str, session=None) -> dict:
    owner, name = parse_repo_url(url)
    session = session or requests.Session()
    repo = _json(session, f"/repos/{owner}/{name}")
    if repo.get("private") or repo.get("archived") or repo.get("disabled"):
        raise RepoError("Private, archived and disabled repositories are unsupported.")
    full_name = repo["full_name"]
    branch = repo["default_branch"]
    sha = _json(session, f"/repos/{full_name}/commits/{branch}")["sha"]
    if not HEX_SHA.fullmatch(sha):
        raise RepoError("Invalid commit hash reported by GitHub.")
    tree = _json(session, f"/repos/{full_name}/git/trees/{sha}?recursive=1")
    if tree.get("truncated"):
        raise RepoError("Large source tree requires manual review.")
    paths = _tree_paths(tree)
    platform = detect_android(paths)
    routes = route_for_paths(paths)
    license_id = (repo.get("license") or {}).get("spdx_id") or "NOASSERTION"
    permitted = license_id in REDISTRIBUTABLE
    # GitHub releases are advisory and may include a malicious APK. Do not call them verified.
    releases = []
    try:
        data = _json(session, f"/repos/{full_name}/releases?per_page=10")
        for rel in data:
            if rel.get("draft") or rel.get("prerelease"):
                continue
            for asset in rel.get("assets", []):
                if (asset.get("name") or "").lower().endswith(".apk"):
                    releases.append({
                        "name": asset["name"], "bytes": asset.get("size", 0),
                        "url": asset["browser_download_url"], "tag": rel.get("tag_name", ""),
                        "source": "upstream-unverified",
                    })
                if len(releases) >= 15:
                    break
            if len(releases) >= 15:
                break
    except (requests.RequestException, RepoError):
        pass
    return {
        "repository": full_name,
        "url": f"https://github.com/{full_name}",
        "description": repo.get("description") or "",
        "stars": repo.get("stargazers_count", 0),
        "owner": repo["owner"]["login"],
        "commit": sha,
        "license": license_id,
        "redistribution_precheck": permitted,
        "android": platform,
        "platform_routes": routes,
        "releases": releases,
        "build_available": permitted and platform["kind"] == "gradle-android"
                           and platform["gradle_wrapper"],
        "warning": "APK assets are unverified. Building untrusted source requires isolated workers and security review.",
    }


def search_repositories(query: str, session=None) -> list[dict]:
    if not isinstance(query, str) or not 2 <= len(query.strip()) <= 80:
        raise RepoError("Search phrase must be 2–80 characters.")
    session = session or requests.Session()
    from urllib.parse import quote
    data = _json(session, "/search/repositories?q=" + quote(query.strip() + " archived:false", safe="") +
                 "&sort=stars&order=desc&per_page=12")
    return [{
        "repository": i["full_name"], "description": i.get("description") or "",
        "stars": i.get("stargazers_count", 0), "url": i["html_url"],
        "owner": i["owner"]["login"],
    } for i in data.get("items", [])]


def build_plan(record: dict, module: str | None = None) -> dict:
    if not record.get("redistribution_precheck"):
        raise RepoError("Cannot offer community builds without a recognized redistribution license.")
    android = record["android"]
    if android["kind"] != "gradle-android" or not android["gradle_wrapper"]:
        raise RepoError("Repository is not a supported Gradle Android application.")
    modules = android["modules"]
    chosen = module or ("app" if "app" in modules else modules[0])
    if chosen not in modules or not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", chosen) or any(x in {".",".."} for x in chosen.split("/")):
        raise RepoError("Requested Android module not detected.")
    task = ":" + ":".join(chosen.split("/")) + ":assembleDebug"
    return {
        "repository": record["repository"], "commit": record["commit"],
        "module": chosen, "gradle_task": task,
        "license": record["license"], "status": "plan-only",
        "warning": "Debug APK is not a trusted official release. Never publish before scanning, signing and license checks.",
    }
