"""Opt-in Docker Android build worker for disposable, dedicated hosts only."""
from __future__ import annotations
from collections import deque
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from .core import RepoError, HEX_SHA, build_plan, parse_repo_url

SAFE_IMAGE=re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,139}(?:@sha256:[a-f0-9]{64})?$")
SCRIPT=r'''
set -eu
mkdir -p "$HOME"
git init -q /workspace/source
cd /workspace/source
git remote add origin "https://github.com/$1.git"
git fetch --depth 1 origin "$2"
git checkout --detach FETCH_HEAD
test "$(git rev-parse HEAD)" = "$2"
test -f /opt/openstore/container_preflight.py
JAVA_HOME="$(python3 /opt/openstore/container_preflight.py /workspace/source "$ANDROID_HOME")"
export JAVA_HOME
export PATH="$JAVA_HOME/bin:$PATH"
chmod +x ./gradlew
./gradlew --no-daemon --stacktrace "$3"
test -d "$4/build/outputs/apk"
find "$4/build/outputs/apk" -type f -name '*.apk' -exec sh -c '
 for f do
   n=${f##*/}
   test ! -e "/out/$n" || exit 1
   cp "$f" "/out/$n" || exit 1
 done
' sh {} +
'''

def run_bounded(cmd, timeout, cancelled=None):
    """Drain logs while retaining only a fixed-size tail; kill CLI on stop."""
    tail=deque(maxlen=16)
    p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    def drain():
        while True:
            chunk=p.stdout.read(4096)
            if not chunk: break
            tail.append(chunk)
    thread=threading.Thread(target=drain,daemon=True);thread.start()
    reason=None
    start=time.monotonic()
    try:
        while p.poll() is None:
            if cancelled and cancelled(): reason="cancelled";break
            if time.monotonic()-start>=timeout: reason="timed-out";break
            time.sleep(.2)
    finally:
        if p.poll() is None: p.kill()
        p.wait(timeout=10)
        thread.join(timeout=5)
        p.stdout.close()
    return p.returncode,b"".join(tail).decode("utf-8","replace")[-5000:],reason

def docker_command(plan,image,output,container):
    name,sha=plan["repository"],plan["commit"]
    parse_repo_url("https://github.com/"+name)
    if not HEX_SHA.fullmatch(sha): raise RepoError("Invalid source commit")
    if not SAFE_IMAGE.fullmatch(image): raise RepoError("Invalid Docker image")
    if "," in str(output): raise RepoError("Invalid Docker mount path")
    return ["docker","run","--rm","--init","--name",container,
            "--cpus=2","--memory=5g","--pids-limit=256","--cap-drop=ALL",
            "--security-opt=no-new-privileges","--read-only",
            "--tmpfs=/tmp:rw,size=1g,mode=1777",
            "--tmpfs=/workspace:rw,size=8g,mode=1777",
            "--mount","type=bind,source="+str(output)+",target=/out",
            "--network=bridge","--user=10001:10001","--workdir=/workspace",
            "--env=HOME=/workspace/home","--env=GRADLE_USER_HOME=/workspace/home/.gradle",
            image,"/bin/sh","-c",SCRIPT,"sh",name,sha,plan["gradle_task"],plan["module"]]

def build_in_container(record,destination,image,module=None,consent=False,cancelled=None):
    if not consent: raise RepoError("Explicit isolated build authorization required")
    if not shutil.which("docker"): raise RepoError("Docker required on isolated host")
    plan=build_plan(record,module)
    dest=Path(destination).resolve()
    dest.mkdir(parents=True,exist_ok=True)
    if any(dest.iterdir()): raise RepoError("Build output directory must be empty")
    container="openstore-"+uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix=".worker-",dir=dest) as tmp:
        stage=Path(tmp)
        # Only this fresh mount is writable by the container's unprivileged uid.
        stage.chmod(0o777)
        try:
            code,log,reason=run_bounded(docker_command(plan,image,stage,container),1800,cancelled)
        finally:
            # Also clean up a container if its client was killed or errored.
            try:
                subprocess.run(["docker","rm","-f",container],stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL,timeout=20)
            except (OSError,subprocess.TimeoutExpired): pass
        outputs=[]
        if code==0 and not reason:
            for p in sorted(stage.glob("*.apk")):
                if p.is_file() and not p.is_symlink():
                    shutil.copyfile(p,dest/p.name)
                    outputs.append(p.name)
        return {**plan,"status":"built-unverified" if outputs else "failed",
                "apk_files":outputs,"exit_code":code,"log_tail":log,
                "stop_reason":reason,"warning":"Unverified artifact; no automatic distribution."}
