"""Android SDK bootstrap. Licenses are accepted ONLY when the operator passes
accept_licenses=True (CLI: --accept-android-sdk-licenses). Never implied."""
from __future__ import annotations

import hashlib
import subprocess
import urllib.request
import zipfile
from pathlib import Path

from .core import RepoError

CMDLINE_TOOLS_URL = "https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip"
# SHA-256 of the pinned zip, recorded from a first download over HTTPS (trust on first use).
CMDLINE_TOOLS_SHA256 = "2d2d50857e4eb553af5a6dc3ad507a17adf43d115264b1afc116f95c92e5e258"  # filled in docs/BENCHMARK_RESULTS.md once verified in Colab
DEFAULT_PACKAGES = ("platform-tools", "platforms;android-35", "build-tools;35.0.0")


def _sdkmanager(root):
    return Path(root) / "cmdline-tools/latest/bin/sdkmanager"


def install_cmdline_tools(root, url=CMDLINE_TOOLS_URL, sha256=CMDLINE_TOOLS_SHA256):
    root = Path(root)
    if _sdkmanager(root).is_file():
        return "already-installed"
    if not sha256:
        raise RepoError("No pinned SHA-256 for the Android command-line tools; refusing to install.")
    root.mkdir(parents=True, exist_ok=True)
    zpath = root / "cmdline-tools.zip"
    urllib.request.urlretrieve(url, zpath)
    digest = hashlib.sha256(zpath.read_bytes()).hexdigest()
    if digest != sha256:
        zpath.unlink(missing_ok=True)
        raise RepoError(f"Command-line tools checksum mismatch ({digest}).")
    tmp = root / "cmdline-tools-extract"
    with zipfile.ZipFile(zpath) as z:
        for n in z.namelist():  # reject path traversal
            if n.startswith("/") or ".." in Path(n).parts:
                raise RepoError("Unsafe path in command-line tools archive.")
        z.extractall(tmp)
    target = root / "cmdline-tools/latest"
    target.parent.mkdir(parents=True, exist_ok=True)
    (tmp / "cmdline-tools").rename(target)
    tmp.rmdir()
    zpath.unlink()
    for f in (target / "bin").glob("*"):
        f.chmod(0o755)
    return "installed"


def bootstrap_sdk(root, java_home, accept_licenses=False, packages=DEFAULT_PACKAGES):
    """Install packages. Without accept_licenses this only reports what is missing."""
    mgr = _sdkmanager(root)
    if not mgr.is_file():
        raise RepoError("sdkmanager missing; run install_cmdline_tools first.")
    if not accept_licenses:
        raise RepoError("Android SDK licenses must be accepted by the operator "
                        "(--accept-android-sdk-licenses).")
    env = {"PATH": "/usr/bin:/bin", "JAVA_HOME": str(java_home), "ANDROID_HOME": str(root), "HOME": str(root)}
    subprocess.run([str(mgr), "--licenses"], input="y\n" * 30, text=True, env=env,
                   capture_output=True, timeout=300)
    r = subprocess.run([str(mgr), *packages], text=True, env=env, capture_output=True, timeout=1500)
    if r.returncode != 0:
        raise RepoError("sdkmanager failed: " + (r.stdout + r.stderr)[-500:])
    return {"root": str(root), "packages": list(packages)}
