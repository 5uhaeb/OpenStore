"""Explicitly authorized disposable Android device smoke-test command plan.
No real device commands are executed automatically.
"""
import re
import subprocess
import time
from pathlib import Path

def adb_plan(serial, apk, package, activity, authorized=False):
    if not authorized: raise ValueError("Explicit disposable device authorization required")
    if not re.fullmatch(r"[A-Za-z0-9_.:-]+",serial): raise ValueError("Invalid serial")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+",package): raise ValueError("Invalid package")
    if not re.fullmatch(r"[A-Za-z0-9_.$]+",activity): raise ValueError("Invalid activity")
    apk=Path(apk).resolve()
    if not apk.is_file() or apk.suffix.lower()!=".apk": raise ValueError("Expected APK")
    prefix=("adb","-s",serial)
    return (prefix+("install",str(apk)),prefix+("shell","am","start","-W","-n",package+"/"+activity),prefix+("shell","pidof",package))

def interpret_launch(exit_code, output):
    return exit_code==0 and bool(re.search(r"^Status: ok\s*$",output,re.M)) and not re.search(r"(?im)^Error",output)



def wait_for_ready(serial, runner=None, *, timeout=600, poll_interval=5,
                   clock=time.monotonic, sleep=time.sleep):
    """Read-only, bounded readiness gate; online ADB alone is not boot readiness.

    Require completed Android boot, a responsive package manager and a
    responsive activity service on two consecutive passes. Transient ADB
    failures/timeouts are retried; no install can occur before this gate.
    """
    if not re.fullmatch(r"[A-Za-z0-9_.:-]+",serial): raise ValueError("Invalid serial")
    if not 0 < timeout <= 3600 or not 0 < poll_interval <= timeout:
        raise ValueError("Invalid boot timeout or poll interval")
    runner=runner or subprocess.run
    prefix=("adb","-s",serial)
    deadline=clock()+timeout
    streak=0
    last="device not ready"
    probes=(
        (("get-state",),lambda r:r.stdout.strip()=="device","ADB not online"),
        (("shell","getprop","sys.boot_completed"),lambda r:r.stdout.strip()=="1","Android boot incomplete"),
        (("shell","pm","list","packages","android"),lambda r:"package:android" in [x.strip() for x in r.stdout.splitlines()],"package manager not ready"),
        (("shell","service","check","activity"),lambda r:r.stdout.strip()=="Service activity: found","activity service not ready"),
    )
    while clock()<deadline:
        ready=True
        for args,check,message in probes:
            remaining=deadline-clock()
            if remaining<=0:
                ready=False;break
            try:
                result=runner(list(prefix+args),capture_output=True,text=True,timeout=min(15,remaining))
                if result.returncode!=0 or not check(result):
                    last=message;ready=False;break
            except subprocess.TimeoutExpired:
                last=message+" (probe timed out)";ready=False;break
        streak=streak+1 if ready else 0
        if streak>=2:
            return {"ready":True,"reason":"boot and services responsive","consecutive_passes":streak}
        remaining=deadline-clock()
        if remaining>0:sleep(min(poll_interval,remaining))
    return {"ready":False,"reason":last,"consecutive_passes":streak}

def run_smoke(serial, apk, inspection, authorized=False, runner=None, *,
              boot_timeout=600, boot_poll_interval=5, clock=time.monotonic, sleep=time.sleep):

    """Install and launch on an explicitly authorized disposable Android device.
    Refuse to overwrite an existing app. Never treat a launch as functional acceptance.
    """
    from .apk_inspect import sha256_file
    if not authorized: raise ValueError("Disposable device authorization required")
    if not inspection.get("structurally_valid") or inspection.get("sha256")!=sha256_file(apk):
        raise ValueError("APK inspection missing or digest mismatch")
    package=inspection.get("package","")
    activity=inspection.get("launchable_activity") or ""
    install,launch,pid=adb_plan(serial,apk,package,activity,True)
    prefix=("adb","-s",serial)
    runner=runner or subprocess.run
    def run(args, timeout=90):
        return runner(list(args),capture_output=True,text=True,timeout=timeout)
    readiness=wait_for_ready(serial,runner,timeout=boot_timeout,
                             poll_interval=boot_poll_interval,clock=clock,sleep=sleep)
    result={"sha256":inspection["sha256"],"readiness":readiness,"install":False,
            "launch":False,"process":False,"functional_smoke_test":"not-tested","cleanup":False}
    if not readiness["ready"]: return result
    # List exact package identities; do not rely on localized 'not found' output.
    existing=run(prefix+("shell","pm","list","packages",package))
    if existing.returncode!=0 or ("package:"+package) in existing.stdout.splitlines():
        raise ValueError("Cannot safely install: existing app or package query failed")
    installed=False
    try:
        r=run(install,timeout=240)
        installed=r.returncode==0 and "Success" in r.stdout.splitlines()
        result["install"]=installed
        if not installed: return result
        r=run(launch)
        result["launch"]=interpret_launch(r.returncode,r.stdout)
        if result["launch"]:
            r=run(pid)
            result["process"]=r.returncode==0 and bool(re.fullmatch(r"\d+(?:\s+\d+)*",r.stdout.strip()))
        return result
    finally:
        if installed:
            r=run(prefix+("uninstall",package))
            result["cleanup"]=r.returncode==0 and "Success" in r.stdout.splitlines()

