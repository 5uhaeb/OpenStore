"""Explicit disposable-device Android acceptance command."""
import argparse
import json
from .apk_inspect import inspect_apk
from .device_test import run_smoke

def main():
    p=argparse.ArgumentParser(description="Install, launch and remove a reviewed APK on a disposable test device")
    p.add_argument("apk");p.add_argument("--serial",required=True)
    p.add_argument("--build-tools",required=True);p.add_argument("--authorized-disposable-device",action="store_true")
    p.add_argument("--boot-timeout",type=float,default=600,help="Maximum readiness wait in seconds (up to 3600)")
    a=p.parse_args()
    if not a.authorized_disposable_device:p.error("Explicit disposable-device authorization required")
    info=inspect_apk(a.apk,a.build_tools)
    result=run_smoke(a.serial,a.apk,info,True,boot_timeout=a.boot_timeout)
    print(json.dumps(result,indent=2))
    return 0 if all(result[k] for k in ("install","launch","process","cleanup")) else 1
if __name__=="__main__":raise SystemExit(main())

