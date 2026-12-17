"""Explicit platform-scoped asset changes, with reviewed content digests.
The caller supplies a trusted profile; this does not infer unused assets.
"""
import hashlib
import shutil
from pathlib import Path, PurePosixPath

def _safe(root,rel):
    if not isinstance(rel,str) or not rel or len(rel)>512 or rel.startswith("/") or "\\" in rel or any(p in ("",".","..") for p in rel.split("/")):raise ValueError("unsafe profile path")
    p=root
    for part in rel.split("/"):
        p=p/part
        if p.is_symlink():raise ValueError("symlink profile path")
    if not p.resolve().is_relative_to(root.resolve()):raise ValueError("profile path escapes root")
    return p

def stage_profile(source,dest,*,remove,replace,add,approved=False):
    if approved is not True:raise ValueError("explicit review required")
    source=Path(source);dest=Path(dest)
    if source.is_symlink() or not source.is_dir() or dest.exists() or dest.resolve().is_relative_to(source.resolve()):raise ValueError("separate fresh staging directory required")
    if len(remove)+len(replace)+len(add)>500:raise ValueError("profile too large")
    if len(set(remove)|set(replace)|set(add))!=len(remove)+len(replace)+len(add):raise ValueError("overlapping profile paths")
    for rel,digest in {**remove,**{k:v[0] for k,v in replace.items()}}.items():
        p=_safe(source,rel)
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=digest:raise ValueError("profile preimage mismatch: "+rel)
    for rel,data in add.items():
        if _safe(source,rel).exists() or not isinstance(data,bytes):raise ValueError("profile addition invalid")
    for rel,(_,data) in replace.items():
        if not isinstance(data,bytes):raise ValueError("replacement must be bytes")
    for p in source.rglob("*"):
        if p.is_symlink():raise ValueError("source symlink requires review")
    shutil.copytree(source,dest,ignore=shutil.ignore_patterns(".git"))
    for rel in remove:_safe(dest,rel).unlink()
    for rel,(_,data) in replace.items():_safe(dest,rel).write_bytes(data)
    for rel,data in add.items():
        p=_safe(dest,rel);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    return {"removed":sorted(remove),"replaced":sorted(replace),"added":sorted(add),"requires_target_runtime_validation":True}
