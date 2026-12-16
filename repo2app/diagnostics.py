"""Local build-log diagnosis using pinned MIT AndroidForge code."""
from pathlib import Path
from .vendor.androidforge.diagnose_failure import diagnose

def diagnose_log(path):
    p = Path(path)
    if not p.is_file() or p.stat().st_size > 4 * 1024 * 1024:
        raise ValueError("Expected a local log file no larger than 4 MiB.")
    result = diagnose(p)
    return {"status": result.get("last_status"), "causes": [
        {"label": x["label"], "score": x["score"], "hint": x["hint"]}
        for x in result.get("ranked_causes", [])],
        "advisory_only": True}
