"""Local content-addressed artifact storage. Only for trusted build output.
No artifact is automatically approved for distribution.
"""
import hashlib
import json
import os
import pathlib
import tempfile
import zipfile
import re

MAX_BYTES = 512 * 1024 * 1024
MAX_EXPANDED = 2 * 1024 * 1024 * 1024
MAX_ENTRIES = 50000
HEX = re.compile(r"^[0-9a-f]{64}$")

def inspect_archive(path, kind):
    if kind not in {"apk", "aab", "pwa"}:
        raise ValueError("Unsupported artifact type")
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        if len(infos) > MAX_ENTRIES or sum(i.file_size for i in infos) > MAX_EXPANDED:
            raise ValueError("Archive limits exceeded")
        names = set()
        for i in infos:
            n = i.filename
            parts = n.rstrip("/").split("/")
            if not n or "\\" in n or any(p in {"", ".", ".."} for p in parts) or ":" in parts[0]:
                raise ValueError("Unsafe archive path")
            if n in names or (i.external_attr >> 16) & 0o170000 == 0o120000 or i.flag_bits & 1:
                raise ValueError("Duplicate, symlink or encrypted entry")
            names.add(n)
        required = {"apk": {"AndroidManifest.xml"}, "aab": {"base/manifest/AndroidManifest.xml"}, "pwa": {"index.html", "openstore-manifest.webmanifest"}}[kind]
        if not required <= names:
            raise ValueError("Required archive entries missing")
        if z.testzip() is not None:
            raise ValueError("Corrupt archive")
    return len(infos)

def ingest(source, root, kind, repository, commit):
    """Copy into private storage, check the copied bytes, and publish by digest."""
    from .core import parse_repo_url, HEX_SHA
    parse_repo_url(repository)
    if not HEX_SHA.fullmatch(commit):
        raise ValueError("Full commit required")
    source, root = pathlib.Path(source), pathlib.Path(root)
    if not source.is_file() or source.is_symlink():
        raise ValueError("Expected a regular artifact file")
    root.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=root, prefix=".pending-")
    p = pathlib.Path(tmp)
    h = hashlib.sha256()
    size = 0
    try:
        with os.fdopen(fd, "wb") as out, source.open("rb") as inp:
            while chunk := inp.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_BYTES:
                    raise ValueError("Artifact too large")
                h.update(chunk)
                out.write(chunk)
        entries = inspect_archive(p, kind)
        digest = h.hexdigest()
        target = root / digest
        # Atomic replacement is safe because the name is the hash of these bytes.
        os.replace(p, target)
        return {"sha256": digest, "bytes": size, "kind": kind, "entries": entries,
                "repository": repository, "commit": commit, "official": False,
                "status": "archive-checked", "distribution_approved": False}
    finally:
        p.unlink(missing_ok=True)

def verify_stored(root, digest):
    if not HEX.fullmatch(digest):
        raise ValueError("Invalid artifact digest")
    p = pathlib.Path(root) / digest
    if not p.is_file() or p.is_symlink():
        return False
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest() == digest
