"""Static, fail-closed preflight used inside the dedicated Android builder image."""
import json
import sys
from pathlib import Path
try:
    from .toolchain import detect_requirements, discover_jdks, discover_sdk, select_toolchain
except ImportError:
    from toolchain import detect_requirements, discover_jdks, discover_sdk, select_toolchain

def preflight(source, sdk_root, module="app"):
    req=detect_requirements(source)
    sdk=discover_sdk(sdk_root)
    selection=select_toolchain(req,discover_jdks(),sdk)
    problems=list(selection["problems"])
    # The image is read-only; dependency-driven SDK installation cannot work.
    need=req.get("compile_sdk")
    if need is not None and need not in sdk["platforms"]:
        problems.append(f"SDK platform {need} not installed in builder image")
    if need is not None and not (Path(sdk_root)/"platforms"/f"android-{need}"/"android.jar").is_file():
        problems.append("Required android.jar missing")
    if not any((Path(sdk_root)/"build-tools"/v/"aapt2").is_file() for v in sdk["build_tools"]):
        problems.append("No usable aapt2 in SDK image")
    # Static detection is heuristic, not a guarantee of a successful build.
    return {**selection,"ready":not problems,"problems":problems,"requirements":req}

def main():
    if len(sys.argv)!=3:
        return 2
    r=preflight(sys.argv[1],sys.argv[2])
    print(json.dumps(r),file=sys.stderr)
    if not r["ready"]:
        return 1
    print(r["java_home"])
    return 0

if __name__=="__main__":
    raise SystemExit(main())
