"""Framework-neutral conversion acceptance gate. Missing evidence is never a pass."""
from __future__ import annotations
import re
from collections import Counter
from typing import Any

VALID = {"equivalent", "replacement", "partial", "missing", "blocked"}
ID = re.compile(r"^[a-zA-Z0-9_.:-]{1,120}$")

def evaluate_conversion(features: list[dict], *, original_ids: list[str],
                        baseline: dict | None = None, candidate: dict | None = None) -> dict[str, Any]:
    """Evaluate declared requirements, not file counts. No execution or network I/O.

    Evidence IDs refer to actual retained test reports. The caller must verify them.
    A substitution needs an explicit equivalence test and independent license review.
    """
    if not original_ids or any(not isinstance(x,str) or not ID.fullmatch(x) for x in original_ids) or len(set(original_ids)) != len(original_ids):
        raise ValueError("Nonempty unique original capability IDs required")
    seen = {}
    for row in features:
        if not isinstance(row,dict) or row.get("id") not in original_ids or row["id"] in seen or row.get("status") not in VALID:
            raise ValueError("Invalid or duplicate capability result")
        seen[row["id"]] = row
    gaps=[]; verified=[]
    for key in original_ids:
        row=seen.get(key,{})
        reasons=[]
        if row.get("status") not in {"equivalent","replacement"}: reasons.append(row.get("status","unmapped"))
        for field in ("source_evidence","target_evidence","equivalence_evidence","license_evidence"):
            if not isinstance(row.get(field),str) or not row[field].strip(): reasons.append("missing_"+field)
        if row.get("license_status") != "cleared": reasons.append("license_not_cleared")
        if row.get("device_tested") is not True: reasons.append("device_not_tested")
        if row.get("configured") is not True: reasons.append("provider_not_configured")
        if reasons: gaps.append({"id":key,"reasons":reasons})
        else: verified.append(key)
    parity=not gaps
    measurement_fields=("initial_bytes","installed_bytes","required_download_bytes","peak_ram_bytes","network_bytes")
    optimization={"verified":False,"reason":"missing comparable measurement"}
    if baseline is not None and candidate is not None:
        comparable=all(isinstance(x.get("scope_id"),str) and x["scope_id"] and all(type(x.get(f)) is int and x[f]>=0 for f in measurement_fields) for x in (baseline,candidate))
        if comparable and baseline["scope_id"]==candidate["scope_id"] and baseline["initial_bytes"]>0 and candidate["initial_bytes"]>0:
            b=baseline["installed_bytes"]+baseline["required_download_bytes"]
            c=candidate["installed_bytes"]+candidate["required_download_bytes"]
            if b>0 and c>0:
                ratio=baseline["initial_bytes"]/candidate["initial_bytes"]
                total_ratio=b/c
                optimization={"verified":parity and ratio>=10 and total_ratio>=10,"initial_ratio":ratio,"installed_plus_required_ratio":total_ratio,"reason":"measured; parity required"}
    return {"declared":len(original_ids),"verified":len(verified),"verified_ids":verified,"gaps":gaps,"status_counts":dict(Counter(seen.get(k,{}).get("status","unmapped") for k in original_ids)),"parity_pass":parity,"optimization":optimization,"release_pass":parity and optimization["verified"]}
