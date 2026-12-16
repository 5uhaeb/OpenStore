"""Generate explicit Xcode development-build plans, never execute them."""
from pathlib import Path
import re
from .adapters import Plan

def apple_plan(root, project, scheme, target, host):
    if host != "darwin":
        raise ValueError("Apple compilation requires a macOS/Xcode host")
    root=Path(root).resolve()
    if target not in {"ios-simulator","macos"}:
        raise ValueError("Only development simulator/macOS targets are supported")
    if not re.fullmatch(r"[A-Za-z0-9_. -]{1,100}",scheme):
        raise ValueError("Explicit valid Xcode scheme required")
    p=Path(project)
    if p.is_absolute() or ".." in p.parts or p.suffix not in {".xcodeproj",".xcworkspace"}:
        raise ValueError("Expected a relative Xcode project or workspace")
    resolved=(root/p).resolve()
    if not resolved.is_relative_to(root) or not resolved.is_dir():
        raise ValueError("Project not found inside source")
    flag="-project" if p.suffix==".xcodeproj" else "-workspace"
    sdk="iphonesimulator" if target=="ios-simulator" else "macosx"
    destination="generic/platform=iOS Simulator" if target=="ios-simulator" else "generic/platform=macOS"
    cmd=("xcodebuild",flag,str(p),"-scheme",scheme,"-configuration","Debug",
         "-sdk",sdk,"-destination",destination,"-derivedDataPath","openstore-derived",
         "CODE_SIGNING_ALLOWED=NO","build")
    return Plan("swift",target,(cmd,),("xcodebuild",),
                ("openstore-derived/Build/Products/Debug*/*.app",))
