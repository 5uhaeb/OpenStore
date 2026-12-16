"""Static toolchain detection for Gradle Android projects.

Reads build files only; never executes repository code. Results are heuristics
and are reported as such: a project may still need versions this cannot see.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

# AGP major.minor -> minimum JDK (from the AGP release notes compatibility table).
AGP_MIN_JDK = [((9, 0), 17), ((8, 0), 17), ((7, 0), 11), ((0, 0), 8)]
# Gradle version -> highest Java it can run on (heuristic, from Gradle compatibility matrix).
GRADLE_MAX_JAVA = [((9, 0), 25), ((8, 14), 24), ((8, 10), 23), ((8, 8), 22), ((8, 5), 21),
                   ((8, 3), 20), ((7, 6), 19), ((7, 3), 17), ((7, 0), 16), ((6, 7), 15), ((0, 0), 11)]
MAX_SCAN_BYTES = 512 * 1024


def _ver(text):
    nums = re.findall(r"\d+", text or "")
    return tuple(int(n) for n in nums[:2]) + (0,) * (2 - len(nums[:2])) if nums else None


def _lookup(table, version):
    for floor, value in table:
        if version and version >= floor:
            return value
    return None


def _read(path):
    try:
        if path.is_file() and path.stat().st_size <= MAX_SCAN_BYTES:
            return path.read_text(errors="replace")
    except OSError:
        pass
    return ""


def detect_requirements(source):
    """Return required Gradle/AGP/compileSdk/DSL info from a checked-out source tree."""
    root = Path(source)
    wrapper = _read(root / "gradle/wrapper/gradle-wrapper.properties")
    m = re.search(r"gradle-([\d.]+(?:-[\w.]+)?)-(?:bin|all)\.zip", wrapper)
    gradle = m.group(1) if m else None
    build_files = [p for pat in ("build.gradle", "build.gradle.kts", "settings.gradle",
                                 "settings.gradle.kts", "gradle/libs.versions.toml",
                                 "app/build.gradle", "app/build.gradle.kts")
                   for p in [root / pat]]
    blob = "\n".join(_read(p) for p in build_files)
    agp = None
    for pat in (r'(?im)^\s*(?:agp|android[-_]?gradle[-_]?plugin)\s*=\s*"([^"]+)"', r"com\.android\.tools\.build:gradle:([\d.]+)",
                r"""com\.android\.(?:application|library)['"]\)?\s*version\s*['"]([\d.]+)""",
                r"""id\(?['"]com\.android\.application['"]\)?\s*version\s*['"]([\d.]+)"""):
        m = re.search(pat, blob, re.M)
        if m:
            agp = m.group(1)
            break
    sdk = None
    m = re.search(r"compileSdk(?:Version)?\s*[=\s]\s*\(?(\d+)", blob)
    if m:
        sdk = int(m.group(1))
    if sdk is None and re.search(r"compileSdk(?:Version)?\s*=\s*libs\.versions\.compileSdk\b", blob):
        catalog = _read(root / "gradle/libs.versions.toml")
        m = re.search(r'(?m)^\s*compileSdk\s*=\s*["\']?(\d+)["\']?\s*(?:#.*)?$', catalog)
        if m:
            sdk = int(m.group(1))
    tc = None
    for pat in (r"jvmToolchain\s*\(\s*(\d+)\s*\)", r"JavaLanguageVersion\.of\(\s*(\d+)\s*\)",
                r"JavaVersion\.VERSION_(\d+)(?:_\d+)?\b"):
        found = [int(x) for x in re.findall(pat, blob)]
        if found:
            tc = max(found)
            break
    dsl = "kotlin" if (root / "settings.gradle.kts").is_file() or (root / "build.gradle.kts").is_file() \
        else "groovy" if (root / "settings.gradle").is_file() or (root / "build.gradle").is_file() else None
    gv, av = _ver(gradle), _ver(agp)
    return {"gradle": gradle, "agp": agp, "compile_sdk": sdk, "dsl": dsl,
            "has_wrapper": (root / "gradlew").is_file() and bool(wrapper),
            "java_toolchain": tc,
            "min_jdk": max(x for x in (_lookup(AGP_MIN_JDK, av) if av else None, tc) if x) if (av or tc) else None,
            "max_java": _lookup(GRADLE_MAX_JAVA, gv) if gv else None,
            "agp_detected": agp is not None}


def discover_jdks(extra_dirs=("/usr/lib/jvm",)):
    """Find installed JDKs by reading each JAVA_HOME's `release` file."""
    homes = []
    if os.environ.get("JAVA_HOME"):
        homes.append(Path(os.environ["JAVA_HOME"]))
    for d in extra_dirs:
        p = Path(d)
        if p.is_dir():
            homes += sorted(x for x in p.iterdir() if x.is_dir())
    found, seen = [], set()
    for h in homes:
        try:
            real = h.resolve()
        except OSError:
            continue
        if real in seen or not (real / "bin/javac").is_file():
            continue
        seen.add(real)
        m = re.search(r'JAVA_VERSION="?(\d+)', _read(real / "release"))
        if m:
            found.append({"home": str(real), "major": int(m.group(1))})
    return sorted(found, key=lambda j: j["major"])


def discover_sdk(sdk_root=None):
    raw = sdk_root or os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    root = Path(raw) if raw else None
    if root is None or not root.is_dir():
        return {"root": None, "platforms": [], "build_tools": [], "sdkmanager": None, "licenses_accepted": False}
    def names(sub):
        d = root / sub
        return sorted(p.name for p in d.iterdir()) if d.is_dir() else []
    mgr = root / "cmdline-tools/latest/bin/sdkmanager"
    lic = root / "licenses/android-sdk-license"
    return {"root": str(root),
            "platforms": [int(n.split("-")[1]) for n in names("platforms")
                          if re.fullmatch(r"android-\d+", n)],
            "build_tools": names("build-tools"),
            "sdkmanager": str(mgr) if mgr.is_file() else None,
            "licenses_accepted": lic.is_file()}


def select_toolchain(req, jdks, sdk):
    """Pick a JDK and list problems. ``ready`` is False when any hard problem remains."""
    problems, notes = [], []
    if not req.get("has_wrapper"):
        problems.append("no Gradle wrapper (unsupported by this worker)")
    lo, hi = req.get("min_jdk") or 8, req.get("max_java") or 99
    ok = [j for j in jdks if lo <= j["major"] <= hi]
    chosen = None
    if ok:
        chosen = min(ok, key=lambda j: (abs(j["major"] - 17), j["major"]))
    else:
        problems.append(f"no installed JDK in required range {lo}..{hi if hi != 99 else 'any'}")
    if not req.get("agp_detected"):
        notes.append("AGP version not detected; JDK choice is a guess")
    if not sdk.get("root"):
        problems.append("Android SDK not found (set ANDROID_HOME or bootstrap one)")
    else:
        if not sdk["build_tools"]:
            problems.append("no Android build-tools installed")
        if not sdk["licenses_accepted"]:
            problems.append("Android SDK licenses not accepted by operator")
        need = req.get("compile_sdk")
        if need and need not in sdk["platforms"]:
            notes.append(f"platform {need} not installed; Gradle may auto-install it only if licenses are accepted")
    return {"ready": not problems, "java_home": chosen["home"] if chosen else None,
            "java_major": chosen["major"] if chosen else None, "problems": problems, "notes": notes}
