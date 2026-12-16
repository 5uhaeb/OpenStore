"""Trusted local download export; no public endpoint or automatic approval."""
import hashlib
import os
import tempfile
from pathlib import Path
from .approval import evaluate
from .orchestrator import resolve_private_artifact

def export_approved(store, job, storage, destination, evidence):
    row=store.get(job)
    if row["state"]!="built" or not row["result"]:
        raise ValueError("Job has no completed artifact")
    record=row["result"]
    if not evaluate(record,evidence)["eligible"]:
        raise PermissionError("Required trusted approval evidence missing")
    source=resolve_private_artifact(store,job,storage)
    destination=Path(destination).resolve()
    if destination.is_relative_to(Path(storage).resolve()):
        raise ValueError("Export destination must be outside private storage")
    destination.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=destination.parent,prefix=".export-")
    h=hashlib.sha256()
    try:
        with os.fdopen(fd,"wb") as out,source.open("rb") as inp:
            while chunk:=inp.read(1024*1024):
                h.update(chunk);out.write(chunk)
        if h.hexdigest()!=record["sha256"]:
            raise ValueError("Artifact changed during export")
        # Never overwrite an existing destination.
        os.link(tmp,destination)
        return {"sha256":h.hexdigest(),"path":str(destination),"bytes":destination.stat().st_size}
    finally:
        Path(tmp).unlink(missing_ok=True)
