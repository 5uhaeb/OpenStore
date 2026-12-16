"""Operator-only F-Droid build-server adapter. Outputs remain unsigned/unapproved."""
from pathlib import Path
import re
import subprocess
from .core import HEX_SHA
from .fdroid_recipe import plan_recipe

def server_build_plan(metadata, repository, commit, package, metadata_commit, approved_digest):
    """Require the operator to review the exact metadata and pin its repository revision."""
    if not HEX_SHA.fullmatch(metadata_commit):
        raise ValueError("Full fdroiddata commit required")
    if not re.fullmatch(r"[a-f0-9]{64}", approved_digest):
        raise ValueError("Reviewed metadata SHA-256 required")
    plan = plan_recipe(metadata, repository, commit, package)
    if not plan or plan["metadata_sha256"] != approved_digest:
        raise ValueError("Recipe or reviewed digest does not match")
    return {**plan, "metadata_commit": metadata_commit,
            "argv": ["fdroid", "build", "--server", f"{package}:{plan['version_code']}"],
            "expected_unsigned": f"unsigned/{package}_{plan['version_code']}.apk",
            "status": "reviewed-server-plan-not-built"}

def build_on_fdroid_server(data_root, repository, commit, package, metadata_commit,
                           approved_digest, *, authorized=False, timeout=7200):
    """Run only on a dedicated configured F-Droid build-server controller.
    No automatic publish, signing, force/scan bypass, or local recipe execution.
    The caller must trust and isolate the controller, its config and fdroidserver.
    """
    if not authorized:
        raise ValueError("Explicit isolated F-Droid server authorization required")
    if not 1 <= timeout <= 14400:
        raise ValueError("Invalid timeout")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+", package):
        raise ValueError("Invalid package")
    root = Path(data_root).resolve(strict=True)
    head = subprocess.run(["git","-C",str(root),"rev-parse","HEAD"],
                          capture_output=True,text=True,check=True,timeout=15).stdout.strip()
    if head != metadata_commit:
        raise ValueError("fdroiddata checkout differs from reviewed revision")
    dirty = subprocess.run(["git","-C",str(root),"status","--porcelain","--untracked-files=no"],
                           capture_output=True,text=True,check=True,timeout=15).stdout
    if dirty.strip():
        raise ValueError("Modified tracked fdroiddata files")
    path = root / "metadata" / (package + ".yml")
    if path.is_symlink() or path.parent.is_symlink() or not path.is_file():
        raise ValueError("Metadata must be a regular file")
    with path.open("rb") as stream:
        metadata = stream.read(2_000_001)
    plan = server_build_plan(metadata,repository,commit,package,metadata_commit,approved_digest)
    output = root / plan["expected_unsigned"]
    if output.exists() or output.is_symlink() or output.parent.is_symlink():
        raise ValueError("Fresh unsigned output required")
    result = subprocess.run(plan["argv"], cwd=root, timeout=timeout)
    built = result.returncode == 0 and output.is_file() and not output.is_symlink()
    return {**plan, "status": "built-unsigned-unverified" if built else "failed",
            "exit_code": result.returncode, "artifact": str(output) if built else None,
            "distribution_approved": False}
