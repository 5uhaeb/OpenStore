"""Independent APK metadata and DEX inventory with optional Androguard 4.1.4.
Static inspection is not a malware detector or a proof of safety.
"""
from pathlib import Path
import hashlib
from .apk_inspect import inspect_apk,sha256_file

def review(apk,tools,inspection=None):
    apk=Path(apk)
    before=sha256_file(apk)
    primary=inspection if inspection is not None else inspect_apk(apk,tools)
    if primary.get("sha256")!=before or not primary.get("structurally_valid"):
        raise ValueError("Verified APK required")
    try:
        from androguard.core.apk import APK
        from loguru import logger
    except ImportError:
        return {"sha256":before,"status":"unavailable","approved":False}
    logger.disable("androguard")
    app=APK(str(apk))
    if not app.is_valid_APK(): raise ValueError("Independent APK parsing failed")
    package=app.get_package()
    declared=sorted(set(app.get_permissions()))
    dex=[{"bytes":len(d),"sha256":hashlib.sha256(d).hexdigest()} for d in app.get_all_dex()]
    if before!=sha256_file(apk):raise ValueError("Artifact changed during static review")
    return {"sha256":before,"status":"reviewed-unapproved","package":package,
            "package_matches":package==primary.get("package"),
            "manifest_permissions":declared,
            "aapt_permissions":primary.get("permissions",[]),
            "activities":app.get_activities(),"services":app.get_services(),
            "receivers":app.get_receivers(),"providers":app.get_providers(),
            "dex":dex,"approved":False,
            "limitations":["No malware verdict","No runtime test","Permission lists may differ due to implied permissions"]}
