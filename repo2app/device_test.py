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
