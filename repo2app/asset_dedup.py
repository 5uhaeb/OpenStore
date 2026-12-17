"""Lossless content-based aliasing of staged web assets.
Only exact duplicate bytes are removed. Logical paths and their MIME types
remain unchanged. No source files or network dependencies are modified.
"""
import hashlib
import json
from pathlib import Path

def deduplicate(root):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():raise ValueError("regular asset directory required")
    seen={}; aliases={}; before=0; removed=0
    for p in sorted(root.rglob("*")):
        if p.is_symlink():raise ValueError("asset symlink")
        if not p.is_file():continue
        rel=p.relative_to(root).as_posix()
        if len(rel)>2048 or any(c in rel for c in ("\\","%","\n","\r","\t")):raise ValueError("unsupported asset path")
        data=p.read_bytes();before+=len(data)
        key=(len(data),hashlib.sha256(data).digest())
        prior=seen.get(key)
        if prior is None:
            seen[key]=p;continue
        if prior.read_bytes()!=data:raise ValueError("hash collision")
        aliases[rel]=prior.relative_to(root).as_posix()
        p.unlink();removed+=len(data)
    mapping=json.dumps(aliases,ensure_ascii=True,separators=(",",":"),sort_keys=True)
    if len(mapping.encode())>1024*1024:raise ValueError("alias index too large")
    return {"aliases":aliases,"index":mapping,"original_bytes":before,"unique_bytes":before-removed,"duplicate_bytes":removed,"duplicate_files":len(aliases)}

def verify_aliases(original,staged,aliases):
    original,staged=Path(original),Path(staged)
    for p in original.rglob("*"):
        if not p.is_file():continue
        rel=p.relative_to(original).as_posix()
        target=staged/aliases.get(rel,rel)
        if not target.resolve().is_relative_to(staged.resolve()) or not target.is_file() or p.read_bytes()!=target.read_bytes():return False
    return True
