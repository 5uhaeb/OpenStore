"""Android build-to-inspection-to-private-storage orchestration.
Only an authorized isolated builder may be passed. Never expose to public requests.
"""
from pathlib import Path
import tempfile
from .core import build_plan,parse_repo_url
from .jobs import JobStore,JobConflict
from .worker import build_in_container
from .orchestrator import handoff
from .apk_inspect import inspect_apk

def build_android(record, workdir, build_tools, image, module=None, authorized=False, builder=build_in_container):
    if not authorized: raise ValueError("Explicit isolated build authorization required")
    plan=build_plan(record,module)
    repo="https://github.com/"+plan["repository"]
    parse_repo_url(repo)
    root=Path(workdir).resolve();root.mkdir(parents=True,exist_ok=True)
    jobs=JobStore(root/"jobs.db")
    job=jobs.submit(repo,plan["commit"],"android-gradle",1)
    lease=jobs.claim_specific(job,"android-worker",ttl=3600)
    try:
        with tempfile.TemporaryDirectory(prefix="android-",dir=root) as tmp:
            dest=Path(tmp)
            if builder is build_in_container:
                build=builder(record,str(dest),image,module,consent=True,
                              cancelled=lambda:jobs.get(job)["state"]!="running")
            else:
                build=builder(record,str(dest),image,module,consent=True)
            if build.get("status")!="built-unverified" or build.get("exit_code")!=0:
                raise ValueError("Android compilation failed")
            names=build.get("apk_files",[])
            # Do not guess between variant/split artifacts.
            if len(names)!=1 or Path(names[0]).name!=names[0] or not names[0].endswith(".apk"):
                raise ValueError("Exactly one standalone APK required; split/variant selection pending")
            apk=dest/names[0]
            report=inspect_apk(apk,build_tools)
            if not report["structurally_valid"] or not report["launchable_activity"]:
                raise ValueError("APK verification or launchable activity check failed")
            artifact=handoff(jobs,lease,apk,"apk",root/"artifacts",inspection=report)
        return {"job":job,"artifact":artifact}
    except Exception as exc:
        try: jobs.fail(job,lease["token"],type(exc).__name__)
        except JobConflict: pass
        raise
