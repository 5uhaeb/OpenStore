"""Trusted local adapter handoff. No public API or arbitrary shell execution."""
from pathlib import Path
from .artifact_store import ingest, verify_stored
from .jobs import JobConflict

ROUTE_KINDS = {"android-java":{"apk"},"android-web":{"apk"},"android-gradle":{"apk","aab"}, "pwa-static":{"pwa"},
               "capacitor":{"apk","aab"}, "flutter":{"apk","aab"},
               "expo":{"apk","aab"}, "react-native":{"apk","aab"},
               "bubblewrap":{"apk","aab"}, "tauri":{"apk","aab"}}

def handoff(store, lease, output, kind, storage, inspection=None):
    """Called by a trusted adapter after compilation; never from a user request."""
    spec=lease["spec"]
    if kind not in ROUTE_KINDS.get(spec["route"],set()):
        raise ValueError("Artifact type does not match build route")
    # Check lease before expensive archive work; finish checks again atomically.
    store.heartbeat(lease["id"],lease["token"],ttl=300)
    record=ingest(output,storage,kind,spec["repository"],spec["commit"])
    if not verify_stored(storage,record["sha256"]):
        raise ValueError("Stored artifact integrity failure")
    if inspection is not None:
        if kind!="apk" or not inspection.get("structurally_valid") or inspection.get("sha256")!=record["sha256"]:
            raise ValueError("Inspection evidence does not match artifact")
        record["inspection"]=inspection
    store.finish(lease["id"],lease["token"],record)
    return record

def resolve_private_artifact(store, job, storage):
    """Internal lookup only; no publication authorization implied."""
    row=store.get(job)
    if row["state"]!="built" or not row["result"]:
        raise ValueError("No completed artifact")
    record=row["result"]
    if not verify_stored(storage,record["sha256"]):
        raise ValueError("Stored artifact integrity failure")
    return Path(storage)/record["sha256"]
