"""Android inspection, adapted from Claude's 680509a patch.
Fail closed on tool failure; signatures alone do not establish safety or identity.
"""
import hashlib
import re
import subprocess
from pathlib import Path
from .artifact_store import inspect_archive

def sha256_file(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1<<20),b""): h.update(chunk)
    return h.hexdigest()

def parse_badging(text):
    out={"permissions":sorted(set(re.findall(r"^uses-permission(?:-sdk-\d+)?: name='([^']*)'",text,re.M))),"launchable_activity":None}
    m=re.search(r"^package: name='([^']*)' versionCode='([^']*)' versionName='([^']*)'",text,re.M)
    if m: out.update(package=m.group(1),version_code=m.group(2),version_name=m.group(3))
    for key,pat in (("min_sdk",r"^(?:sdkVersion|minSdkVersion):'([^']+)'"),("target_sdk",r"^targetSdkVersion:'([^']+)'"),("label",r"^(?:application-label:|application: label=)'([^']*)'"),("launchable_activity",r"^launchable-activity: name='([^']*)'")):
        m=re.search(pat,text,re.M);out[key]=m.group(1) if m else None
    return out

def parse_apksigner(text):
    schemes={v:state=="true" for v,state in re.findall(r"^Verified using v([\d.]+) scheme[^:]*: (true|false)\s*$",text,re.M)}
    certs=re.findall(r"^Signer #\d+ certificate SHA-256 digest: ([a-fA-F0-9]{64})\s*$",text,re.M)
    return {"verifies":bool(re.search(r"^Verifies\s*$",text,re.M)) and not bool(re.search(r"^DOES NOT VERIFY",text,re.M)),
            "schemes":schemes,"debug_cert":bool(re.search(r"^Signer #\d+ certificate DN:.*CN=Android Debug(?:,|$)",text,re.M)),
            "certificate_sha256":[c.lower() for c in certs],
            "warnings":[line[:400] for line in text.splitlines() if line.startswith("WARNING:")][:50]}

def _run(cmd):
    r=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
    if r.returncode!=0:
        raise ValueError(f"{Path(cmd[0]).name} failed (exit {r.returncode})")
    return r.stdout+"\n"+r.stderr

def inspect_apk(apk, build_tools):
    apk,bt=Path(apk),Path(build_tools)
    if not apk.is_file() or apk.is_symlink(): raise ValueError("APK not found or not a regular file")
    before=sha256_file(apk)
    inspect_archive(apk,"apk")
    info=parse_badging(_run([str(bt/"aapt2"),"dump","badging",str(apk)]))
    sig=parse_apksigner(_run([str(bt/"apksigner"),"verify","--verbose","--print-certs",str(apk)]))
    after=sha256_file(apk)
    if before!=after: raise ValueError("APK changed during verification")
    ok=bool(info.get("package")) and sig["verifies"] and any(sig["schemes"].values()) and bool(sig["certificate_sha256"])
    return {"sha256":after,"size_bytes":apk.stat().st_size,**info,"signature":sig,
            "build_type":"development (debug-signed)" if sig["debug_cert"] else "signed (identity not established)",
            "structurally_valid":ok,"not_verified":["install","launch","runtime behaviour","malware safety","publisher identity"]}
