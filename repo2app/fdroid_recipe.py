"""Read-only exact-revision F-Droid conversion planning. Never executes recipes."""
import hashlib
import re
from .core import parse_repo_url, HEX_SHA

def plan_recipe(metadata, repository, commit, package):
    if len(metadata)>2_000_000: raise ValueError("Metadata too large")
    if not HEX_SHA.fullmatch(commit): raise ValueError("Full source revision required")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+",package): raise ValueError("Invalid package")
    import yaml
    data=yaml.safe_load(metadata)
    if not isinstance(data,dict) or data.get("RepoType")!="git": return None
    try:
        if tuple(x.lower() for x in parse_repo_url(data["Repo"].removesuffix(".git")))!=tuple(x.lower() for x in parse_repo_url(repository.removesuffix(".git"))): return None
    except (ValueError,KeyError,TypeError,AttributeError): return None
    matches=[b for b in data.get("Builds",[]) if isinstance(b,dict) and b.get("commit")==commit and not b.get("disable")]
    if len(matches)!=1:return None
    b=matches[0]
    version=b.get("versionCode")
    if type(version)!=int or version<=0:raise ValueError("Invalid version code")
    return {"route":"fdroid","repository":repository,"commit":commit,"package":package,
            "version_code":version,"metadata_sha256":hashlib.sha256(metadata).hexdigest(),
            "license":data.get("License"),"recipe":b,"requires_review":True,
            "status":"planned-not-built","distribution_approved":False}
