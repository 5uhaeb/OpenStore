"""Single-command source-pinned direct Android build and private artifact handoff."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
from .core import parse_repo_url,HEX_SHA,REDISTRIBUTABLE
from .jobs import JobStore,JobConflict
from .orchestrator import handoff
from .direct_android import build_java
from .web_android import build_web
from .touch_controls import normalize_controls
from .build_cache import cache_key,toolchain_fingerprint,read_cached,write_cached

def convert(repository,commit,license_id,route,workdir,platform,r8,tools,authorized=False,package=None,name=None,no_cache=False,web_root=".",target_sdk=28,entry_page="index.html",version_code=1,touch_controls=None):
    if touch_controls is not None:
        touch_controls=normalize_controls(touch_controls)
        if route!="android-web": raise ValueError("Touch controls require web route")
    if not authorized: raise ValueError("Explicit source and redistribution review required")
    owner,repo=parse_repo_url(repository)
    if not HEX_SHA.fullmatch(commit) or license_id not in REDISTRIBUTABLE: raise ValueError("Reviewed commit and license required")
    if route not in {"android-java","android-web"}: raise ValueError("Unsupported direct route")
    root=Path(workdir).resolve();root.mkdir(parents=True,exist_ok=True)
    jobs=JobStore(root/"jobs.db");job=jobs.submit(repository,commit,route,1)
    lease=jobs.claim_specific(job,"direct-android",ttl=1800)
    try:
        spec={"repository":repository,"commit":commit,"license":license_id,"route":route,
              "package":package,"name":name,"web_root":web_root,"target_sdk":target_sdk,"entry_page":entry_page,"version_code":version_code,"toolchain":toolchain_fingerprint(platform,r8,tools)}
        if touch_controls is not None: spec["touch_controls"]=touch_controls
        key=cache_key(spec)
        cached=None if no_cache else read_cached(root/"cache",key,root/"artifacts",tools,spec,root/"dev-keys")
        if cached:
            path,report=cached
            report.update(repository=repository,commit=commit,license=license_id,official=False,distribution_approved=False)
            artifact=handoff(jobs,lease,path,"apk",root/"artifacts",inspection=report)
            return {"job":job,"artifact":artifact,"cache_hit":True}
        with tempfile.TemporaryDirectory(prefix="source-",dir=root) as t:
            p=Path(t);src=p/"src"
            def git(*args):
                return subprocess.run(["git","-c","core.hooksPath=/dev/null","-c","protocol.file.allow=never",*args],cwd=p,check=True,capture_output=True,text=True,timeout=120).stdout.strip()
            git("init",str(src))
            git("-C",str(src),"fetch","--depth=1",f"https://github.com/{owner}/{repo}.git",commit)
            git("-C",str(src),"checkout","--detach","FETCH_HEAD")
            if git("-C",str(src),"rev-parse","HEAD")!=commit: raise ValueError("Source commit mismatch")
            if any(x.startswith("160000 ") for x in git("-C",str(src),"ls-files","--stage").splitlines()): raise ValueError("Submodules require review")
            output=p/"app.apk"
            args=(src,output,platform,r8,tools,repository,commit,license_id)
            result=build_java(*args,True,key_root=root/"dev-keys") if route=="android-java" else build_web(*args,package,name,True,key_root=root/"dev-keys",web_root=web_root,target_sdk=target_sdk,entry_page=entry_page,version_code=version_code,**({"touch_controls":touch_controls} if touch_controls is not None else {}))
            artifact=handoff(jobs,lease,output,"apk",root/"artifacts",inspection=result)
        from .dev_keys import identity
        from .apk_inspect import sha256_file
        signing_key=root/"dev-keys"/(identity(repository,result["package"])+".p12")
        cache_warning=None
        try:
            write_cached(root/"cache",key,spec,artifact["sha256"],sha256_file(signing_key))
        except OSError:
            cache_warning="Artifact stored successfully; cache metadata could not be saved"
        return {"job":job,"artifact":artifact,"cache_hit":False,"cache_warning":cache_warning}
    except Exception as exc:
        try:jobs.fail(job,lease["token"],type(exc).__name__)
        except JobConflict:pass
        raise

def main():
    p=argparse.ArgumentParser()
    p.add_argument("repository");p.add_argument("--commit",required=True);p.add_argument("--license",required=True)
    p.add_argument("--route",choices=["android-java","android-web"],required=True)
    p.add_argument("--workdir",required=True);p.add_argument("--platform",required=True);p.add_argument("--r8",required=True)
    p.add_argument("--tools",required=True);p.add_argument("--package");p.add_argument("--name");p.add_argument("--authorized",action="store_true")
    p.add_argument("--no-cache",action="store_true")
    p.add_argument("--web-root",default=".");p.add_argument("--target-sdk",type=int,default=28)
    p.add_argument("--entry-page",default="index.html");p.add_argument("--version-code",type=int,default=1)
    a=p.parse_args()
    print(json.dumps(convert(a.repository,a.commit,a.license,a.route,a.workdir,a.platform,a.r8,a.tools,a.authorized,a.package,a.name,a.no_cache,a.web_root,a.target_sdk,a.entry_page,a.version_code),indent=2))
if __name__=="__main__":main()
