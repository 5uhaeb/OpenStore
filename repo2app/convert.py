"""Operator-authorized single-command static repository packaging.
No repository scripts are executed. Use only reviewed browser-ready source.
"""
import argparse
import json
import pathlib
import subprocess
import tempfile
from .core import parse_repo_url, HEX_SHA, REDISTRIBUTABLE
from .jobs import JobStore
from .orchestrator import handoff
from .static_web import package_static

def convert_static(repository, commit, license_id, name, workdir, authorized=False):
    if not authorized:
        raise ValueError("Explicit source and redistribution review required")
    owner, repo=parse_repo_url(repository)
    if not HEX_SHA.fullmatch(commit) or license_id not in REDISTRIBUTABLE:
        raise ValueError("Full commit and reviewed license required")
    root=pathlib.Path(workdir).resolve()
    root.mkdir(parents=True,exist_ok=True)
    jobs=JobStore(root/"jobs.db")
    job=jobs.submit(repository,commit,"pwa-static",1)
    # Claim this exact job, not an unrelated queued job.
    lease=jobs.claim_specific(job,"local-static",ttl=600)
    try:
        with tempfile.TemporaryDirectory(prefix="source-",dir=root) as tmp:
            p=pathlib.Path(tmp)
            src=p/"src"
            def git(*args):
                return subprocess.run(["git","-c","core.hooksPath=/dev/null","-c","protocol.file.allow=never",*args],
                                      cwd=p,check=True,capture_output=True,text=True,timeout=120).stdout.strip()
            git("init",str(src))
            git("-C",str(src),"fetch","--depth=1",f"https://github.com/{owner}/{repo}.git",commit)
            git("-C",str(src),"checkout","--detach","FETCH_HEAD")
            if git("-C",str(src),"rev-parse","HEAD")!=commit:
                raise ValueError("Source commit mismatch")
            # Refuse nested gitlinks: they require an independent provenance review.
            if any(line.startswith("160000 ") for line in git("-C",str(src),"ls-files","--stage").splitlines()):
                raise ValueError("Submodules require manual review")
            output=p/"artifact.zip"
            package_static(src,output,name,repository,commit,license_id)
            result=handoff(jobs,lease,output,"pwa",root/"artifacts")
        return {"job":job,**result}
    except Exception as exc:
        try: jobs.fail(job,lease["token"],type(exc).__name__)
        except Exception: pass
        raise

def main():
    p=argparse.ArgumentParser()
    p.add_argument("repository")
    p.add_argument("--commit",required=True)
    p.add_argument("--license",required=True)
    p.add_argument("--name",required=True)
    p.add_argument("--workdir",required=True)
    p.add_argument("--authorized",action="store_true")
    a=p.parse_args()
    print(json.dumps(convert_static(a.repository,a.commit,a.license,a.name,a.workdir,a.authorized),indent=2))

if __name__=="__main__":
    main()
