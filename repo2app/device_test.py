"""Explicitly authorized disposable Android device smoke-test command plan.
No real device commands are executed automatically.
"""
import re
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


def run_smoke(serial, apk, inspection, authorized=False, runner=None):
    """Install and launch on an explicitly authorized disposable Android device.
    Refuse to overwrite an existing app. Never treat a launch as functional acceptance.
    """
    import subprocess
    from .apk_inspect import sha256_file
    if not authorized: raise ValueError("Disposable device authorization required")
    if not inspection.get("structurally_valid") or inspection.get("sha256")!=sha256_file(apk):
        raise ValueError("APK inspection missing or digest mismatch")
    package=inspection.get("package","")
    activity=inspection.get("launchable_activity") or ""
    install,launch,pid=adb_plan(serial,apk,package,activity,True)
    prefix=("adb","-s",serial)
    runner=runner or subprocess.run
    def run(args):
        return runner(list(args),capture_output=True,text=True,timeout=90)
    state=run(prefix+("get-state",))
    if state.returncode!=0 or state.stdout.strip()!="device":
        raise ValueError("Authorized device not connected")
    # List exact package identities; do not rely on localized 'not found' output.
    existing=run(prefix+("shell","pm","list","packages",package))
    if existing.returncode!=0 or ("package:"+package) in existing.stdout.splitlines():
        raise ValueError("Cannot safely install: existing app or package query failed")
    installed=False
    result={"sha256":inspection["sha256"],"install":False,"launch":False,
            "process":False,"functional_smoke_test":"not-tested","cleanup":False}
    try:
        r=run(install)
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
