"""Private local cache for source-pinned direct Android development builds.
Cache records are trusted local metadata, not public approval evidence.
"""
import hashlib
import json
import os
import tempfile
from pathlib import Path
from .apk_inspect import inspect_apk,sha256_file
from .artifact_store import HEX,verify_stored

def cache_key(spec):
    return hashlib.sha256(json.dumps(spec,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def toolchain_fingerprint(platform,r8,tools):
    import shutil
    import subprocess
    paths=[Path(platform),Path(r8)]
    for name in ("aapt2","zipalign","apksigner"):
        paths.append(Path(tools)/name)
    for name in ("java","javac","keytool"):
        executable=shutil.which(name)
        if not executable: raise ValueError("Missing Java tool")
        paths.append(Path(executable))
    # Ubuntu APKSigner is a launcher script, so also hash its implementation.
    for signer in (Path("/usr/share/java/apksigner.jar"),Path(tools)/"lib/apksigner.jar"):
        if signer.is_file(): paths.append(signer)
    versions={}
    for name in ("java","javac"):
        p=subprocess.run([name,"-version"],capture_output=True,text=True,timeout=15,check=True)
        versions[name]="\n".join(line for line in (p.stdout+p.stderr).splitlines() if not line.startswith("[") and "warning" not in line.lower())
    # Include all package source files to invalidate on engine code changes.
    code=Path(__file__).parent
    return {"files":{str(p.resolve()):sha256_file(p) for p in paths},
            "versions":versions,"engine":{p.name:sha256_file(p) for p in sorted(code.glob("*.py"))}}

def read_cached(root, key, storage, tools, expected, signing_root=None):
    if not HEX.fullmatch(key): raise ValueError("Invalid cache key")
    p=Path(root)/(key+".json")
    try:
        if p.is_symlink():return None
        record=json.loads(p.read_text())
        if record.get("spec")!=expected:return None
        digest=record["sha256"]
        if not verify_stored(storage,digest):return None
        path=Path(storage)/digest
        report=inspect_apk(path,tools)
        if not report["structurally_valid"] or not report["signature"]["debug_cert"]:return None
        if signing_root is not None:
            from .dev_keys import identity
            signing_key=Path(signing_root)/(identity(expected["repository"],report["package"])+".p12")
            if signing_key.is_symlink() or not signing_key.is_file() or record.get("key_sha256")!=sha256_file(signing_key):
                return None
        return path,report
    except (OSError,ValueError,KeyError,TypeError):return None

def write_cached(root,key,spec,digest,key_sha256=None):
    if not HEX.fullmatch(key) or not HEX.fullmatch(digest):raise ValueError("Invalid digest")
    root=Path(root);root.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=root,prefix=".cache-")
    try:
        with os.fdopen(fd,"w") as f:json.dump({"spec":spec,"sha256":digest,"key_sha256":key_sha256},f,sort_keys=True)
        os.replace(tmp,root/(key+".json"))
    finally:Path(tmp).unlink(missing_ok=True)
