"""Operator-controlled candidate signing; never approve public distribution.
Keys stay on a trusted signing host and are never sent to a compiler.
"""
import os
import re
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path
from .apk_inspect import inspect_apk,sha256_file

def _private_file(path):
    p=Path(path)
    if p.is_symlink() or not p.is_file() or stat.S_IMODE(p.stat().st_mode)&0o077:
        raise ValueError("Signing material must be a private regular file (0600)")
    return p.resolve()

def sign_candidate(apk,output,tools,keystore,alias,store_password_file,key_password_file,
                   expected_input_sha256,expected_certificate_sha256,authorized=False):
    if not authorized:raise ValueError("Explicit trusted signing authorization required")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}",alias):raise ValueError("Invalid key alias")
    for digest in (expected_input_sha256,expected_certificate_sha256):
        if not isinstance(digest,str) or not re.fullmatch(r"[a-f0-9]{64}",digest):raise ValueError("Expected SHA-256 required")
    ks,sp,kp=map(_private_file,(keystore,store_password_file,key_password_file))
    apk=Path(apk).resolve();output=Path(output).resolve();tools=Path(tools).resolve()
    if output.exists():raise ValueError("Output already exists")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".sign-",dir=output.parent) as t:
        p=Path(t);src=p/"input.apk";dest=p/"candidate.apk"
        shutil.copyfile(apk,src)
        if sha256_file(src)!=expected_input_sha256:raise ValueError("Input APK digest mismatch")
        before=inspect_apk(src,tools)
        if not before["structurally_valid"]:raise ValueError("Invalid input APK")
        # APKSigner consumes password-file lines sequentially for the same path.
        # Separate private copies support identical store and key passwords safely.
        store_pw=p/"store.pass";key_pw=p/"key.pass"
        for original,dest_pw in ((sp,store_pw),(kp,key_pw)):
            fd=os.open(dest_pw,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,"wb") as out,original.open("rb") as inp:shutil.copyfileobj(inp,out)
        r=subprocess.run([str(tools/"apksigner"),"sign","--ks",str(ks),"--ks-key-alias",alias,
            "--ks-pass","file:"+str(store_pw),"--key-pass","file:"+str(key_pw),"--out",str(dest),str(src)],
            capture_output=True,text=True,timeout=120)
        if r.returncode:raise ValueError("Candidate signing failed")
        after=inspect_apk(dest,tools)
        if not after["structurally_valid"] or after["signature"]["debug_cert"] or after["signature"]["certificate_sha256"]!=[expected_certificate_sha256]:
            raise ValueError("Candidate certificate verification failed")
        for k in ("package","version_code","version_name","permissions","launchable_activity"):
            if before.get(k)!=after.get(k):raise ValueError("Candidate metadata changed")
        os.link(dest,output)
        return {"input_sha256":expected_input_sha256,"inspection":after,"official":False,
                "distribution_approved":False,"status":"candidate-signed-unapproved"}
