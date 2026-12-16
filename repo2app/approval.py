"""Fail-closed policy for distribution eligibility; evidence must come from trusted validators."""
from .artifact_store import HEX

REQUIRED = ("license_review","source_provenance","archive_integrity",
            "dependency_review","security_review","install_test","launch_test","functional_smoke_test")

def evaluate(record, evidence):
    """Pure policy evaluation, not a public API or a signature verifier.
    Only trusted internal evidence is acceptable. No user-submitted booleans.
    """
    digest=record.get("sha256","")
    if not isinstance(digest,str) or not HEX.fullmatch(digest):
        raise ValueError("Invalid artifact digest")
    kind=record.get("kind")
    if kind not in {"apk","aab","pwa"}:
        raise ValueError("Unsupported artifact kind")
    required=list(REQUIRED)
    if kind in {"apk","aab"}:
        required += ["signature_verified","release_signing","permissions_review"]
    missing=[]
    for gate in required:
        item=evidence.get(gate)
        if not isinstance(item,dict) or item.get("sha256")!=digest or item.get("passed") is not True or not item.get("reference"):
            missing.append(gate)
    return {"sha256":digest,"eligible":not missing,"missing":missing,"official":False,
            "note":"Eligibility is not publication or a guarantee of safety."}
