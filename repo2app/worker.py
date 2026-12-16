"""Opt-in Docker build worker. NEVER run this code from an unauthenticated web request."""
from __future__ import annotations
import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
from urllib.parse import quote

from .core import RepoError, HEX_SHA, build_plan

SAFE_IMAGE = re.compile(r"^[a-zA-Z0-9_.:/-]{1,140}$")


def build_in_container(record: dict, destination: str, image: str,
                       module: str | None = None, consent: bool = False) -> dict:
    if not consent:
        raise RepoError("Explicit operator confirmation required for untrusted source execution.")
    if not SAFE_IMAGE.fullmatch(image) or "@sha256:" in image:
        raise RepoError("Invalid or unsupported Docker image name.")
    if not shutil.which("docker"):
        raise RepoError("Docker is required on the isolated build host.")
    plan = build_plan(record, module)
    sha, name = plan["commit"], plan["repository"]
    if not HEX_SHA.fullmatch(sha) or not re.fullmatch(r"[\w.-]+/[\w.-]+", name):
        raise RepoError("Invalid source identity.")
    dest = pathlib.Path(destination).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    # Git clone and compilation both happen inside the isolated container.
    # The mounted output is the only host-writeable directory.
    script = (
        "set -eu; "
        "git init -q /workspace/source; cd /workspace/source; "
        "git remote add origin https://github.com/" + name + ".git; "
        "git fetch --depth 1 origin " + sha + "; "
        "git checkout --detach FETCH_HEAD; "
        "chmod +x ./gradlew; "
        "./gradlew --no-daemon --stacktrace " + plan["gradle_task"] + "; "
        "find . -path '*/build/outputs/apk/*' -name '*.apk' "
        "-type f -exec cp '{}' /out/ \;"
    )
    cmd = [
        "docker", "run", "--rm", "--init",
        "--cpus=2", "--memory=5g", "--pids-limit=256",
        "--cap-drop=ALL", "--security-opt=no-new-privileges",
        "--read-only", "--tmpfs=/tmp:rw,size=1g",
        "--tmpfs=/workspace:rw,size=6g",
        "--mount", "type=bind,source=" + str(dest) + ",target=/out",
        "--network=bridge", # Dependencies may require the internet. No secrets passed.
        "--user=10001:10001", "--workdir=/workspace",
        image, "/bin/sh", "-c", script,
    ]
    # Output is deliberately bounded; the caller cannot supply shell code.
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired as exc:
        raise RepoError("Build exceeded the 15 minute worker time limit.") from exc
    apks = sorted(p.name for p in dest.glob("*.apk") if p.is_file())
    return {
        **plan, "status": "built-unverified" if result.returncode == 0 and apks else "failed",
        "apk_files": apks, "exit_code": result.returncode,
        "log_tail": (result.stdout + "\n" + result.stderr)[-5000:],
        "warning": "UNVERIFIED artifact. Do not distribute without security, provenance, license and signing checks.",
    }
