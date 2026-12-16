"""Per-project development signing identities, local trusted host only.
These are NOT release keys. Do not mount this directory into untrusted builders.
"""
import hashlib
import json
import os
import stat
import subprocess
import tempfile
from pathlib import Path

def identity(repository, package):
    return hashlib.sha256(json.dumps([repository.lower().removesuffix(".git").rstrip("/"),package],separators=(",",":")).encode()).hexdigest()

def development_key(root, repository, package):
    root=Path(root)
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    if root.is_symlink() or stat.S_IMODE(root.stat().st_mode)&0o077:
        raise ValueError("Development key directory must be private (0700)")
    key=root/(identity(repository,package)+".p12")
    if not key.exists():
        # Publish only a complete key, without replacing a concurrent creator.
        with tempfile.TemporaryDirectory(dir=root,prefix=".key-") as tmp:
            staged=Path(tmp)/"key.p12"
            r=subprocess.run(["keytool","-genkeypair","-keystore",str(staged),
                "-storetype","PKCS12","-storepass","android","-keypass","android",
                "-alias","androiddebugkey","-keyalg","RSA","-keysize","2048",
                "-validity","3650","-dname","CN=Android Debug,O=OpenStore,C=US"],
                capture_output=True,text=True,timeout=60)
            if r.returncode: raise ValueError("Development key generation failed")
            staged.chmod(0o600)
            try: os.link(staged,key)
            except FileExistsError: pass
    if key.is_symlink() or not key.is_file() or stat.S_IMODE(key.stat().st_mode)&0o077:
        raise ValueError("Unsafe development key file")
    return key
