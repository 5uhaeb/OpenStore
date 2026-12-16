"""Offline SBOM inventory from npm lockfiles; optional OSV-Scanner CLI.
A missing scanner, failed scan, or absent lockfile is never a clean result.
"""
import json
import subprocess
import shutil
from pathlib import Path

def npm_inventory(root):
    path=Path(root)/"package-lock.json"
    if not path.is_file(): raise ValueError("npm lockfile missing")
    data=json.loads(path.read_text())
    if data.get("lockfileVersion") not in (2,3): raise ValueError("Unsupported npm lockfile version")
    packages=data.get("packages")
    if not isinstance(packages,dict): raise ValueError("Missing package inventory")
    out=[]
    for key,pkg in sorted(packages.items()):
        if not key: continue
        name=pkg.get("name") or key.rsplit("node_modules/",1)[-1]
        version=pkg.get("version")
        if not version or pkg.get("link"):
            out.append({"name":name,"version":version,"unresolved":True})
        else:
            out.append({"name":name,"version":version,"unresolved":False})
    return out

def scan_osv(root, timeout=180):
    root=Path(root).resolve()
    scanner=shutil.which("osv-scanner")
    if not scanner: return {"status":"unavailable","approved":False}
    try:
        r=subprocess.run([scanner,"scan","source","--recursive","--format","json",str(root)],capture_output=True,text=True,timeout=timeout)
        data=json.loads(r.stdout)
    except (OSError,ValueError,subprocess.TimeoutExpired):
        return {"status":"failed","approved":False}
    if r.returncode not in (0,1) or not isinstance(data,dict) or not isinstance(data.get("results"),list):
        return {"status":"failed","approved":False}
    return {"status":"reported","exit_code":r.returncode,"report":data,"approved":False}
