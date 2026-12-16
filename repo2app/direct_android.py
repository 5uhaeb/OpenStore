"""Restricted, operator-reviewed Android Java source and static web APK builder.

Uses AAPT2, javac, D8, zipalign and APKSigner without executing repository
build scripts. It is not a replacement for Gradle/AGP or modern SDKs.
Development keys can be project-scoped; output is never approved for distribution.
"""
import hashlib
import pathlib
import re
import shutil
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from .apk_inspect import inspect_apk
from .core import REDISTRIBUTABLE, HEX_SHA, parse_repo_url

ANDROID = "{http://schemas.android.com/apk/res/android}"
R8_SHA256 = "a8c90b67361489d16673501796834405c3a84f34f64754a69273695d629bc05b"
PACKAGE = re.compile(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+")
MAX_FILES = 3000
MAX_BYTES = 64 * 1024 * 1024

def _run(*args):
    r=subprocess.run([str(a) for a in args],capture_output=True,text=True,timeout=180)
    if r.returncode:
        raise ValueError(f"{pathlib.Path(str(args[0])).name} failed: {(r.stdout+r.stderr)[-2500:]}")
    return r.stdout

def _copy_tree(source,dest,suffixes=None):
    count=total=0
    for p in sorted(source.rglob("*")):
        rel=p.relative_to(source)
        if any(x.startswith(".") or x in {"node_modules","build","__pycache__"} for x in rel.parts):
            continue
        if p.is_symlink(): raise ValueError("Source symlink forbidden")
        if not p.is_file(): continue
        if suffixes is not None and p.suffix.lower() not in suffixes: continue
        total+=p.stat().st_size;count+=1
        if total>MAX_BYTES or count>MAX_FILES: raise ValueError("Source limits exceeded")
        q=dest/rel;q.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,q)
    return count

def _build(project,output,platform_jar,r8_jar,tools,source_url,commit,license_id,key_root=None):
    parse_repo_url(source_url)
    if not HEX_SHA.fullmatch(commit) or license_id not in REDISTRIBUTABLE:
        raise ValueError("Reviewed commit and license required")
    platform_jar=pathlib.Path(platform_jar).resolve();r8_jar=pathlib.Path(r8_jar).resolve()
    if not platform_jar.is_file() or not r8_jar.is_file(): raise ValueError("Toolchain missing")
    if hashlib.sha256(r8_jar.read_bytes()).hexdigest()!=R8_SHA256: raise ValueError("Unrecognized D8 JAR")
    tools=pathlib.Path(tools).resolve();output=pathlib.Path(output).resolve()
    if output.exists(): raise ValueError("Output already exists")
    output.parent.mkdir(parents=True,exist_ok=True)
    manifest=project/"AndroidManifest.xml"
    root=ET.parse(manifest).getroot()
    package=root.get("package","")
    if not PACKAGE.fullmatch(package): raise ValueError("Invalid manifest package")
    sdk=root.find("uses-sdk")
    minimum=sdk.get(ANDROID+"minSdkVersion","21") if sdk is not None else "21"
    if not minimum.isdigit(): raise ValueError("Numeric minimum SDK required")
    gen=project/"gen";gen.mkdir();classes=project/"classes";classes.mkdir()
    dex=project/"dex";dex.mkdir()
    raw=project/"base.apk";aligned=project/"aligned.apk"
    args=[tools/"aapt2","link","-o",raw,"-I",platform_jar,"--manifest",manifest,"--java",gen]
    if (project/"res").is_dir() and any((project/"res").rglob("*")):
        resources=project/"resources.zip"
        _run(tools/"aapt2","compile","--dir",project/"res","-o",resources)
        args.append(resources)
    if (project/"assets").is_dir(): args.extend(["-A",project/"assets"])
    _run(*args)
    java=list((project/"src").rglob("*.java"))+list(gen.rglob("*.java"))
    if not java: raise ValueError("No Java source")
    _run("javac","-source","8","-target","8","-bootclasspath",platform_jar,"-proc:none","-d",classes,*java)
    cls=list(classes.rglob("*.class"))
    _run("java","-cp",r8_jar,"com.android.tools.r8.D8","--min-api",minimum,"--lib",platform_jar,"--output",dex,*cls)
    with zipfile.ZipFile(raw,"a") as z:
        for item in sorted(dex.glob("*.dex")): z.write(item,item.name)
        z.writestr("assets/openstore-source.txt",f"{source_url}\n{commit}\n{license_id}\nUnofficial development build\n")
        if (project/"LICENSE").is_file(): z.write(project/"LICENSE","assets/upstream-LICENSE.txt")
    _run(tools/"zipalign","-f","4",raw,aligned)
    key=project/"dev.p12"
    if key_root is not None:
        from .dev_keys import development_key
        key=development_key(key_root,source_url,package)
    else:
        _run("keytool","-genkeypair","-keystore",key,"-storetype","PKCS12","-storepass","android","-keypass","android","-alias","androiddebugkey","-keyalg","RSA","-keysize","2048","-validity","365","-dname","CN=Android Debug,O=OpenStore,C=US")
    signed=project/"signed.apk"
    _run(tools/"apksigner","sign","--ks",key,"--ks-pass","pass:android","--key-pass","pass:android","--out",signed,aligned)
    info=inspect_apk(signed,tools)
    if not info["structurally_valid"] or not info["signature"]["debug_cert"]:
        raise ValueError("Development APK verification failed")
    with output.open("xb") as out,signed.open("rb") as inp: shutil.copyfileobj(inp,out)
    return {**info,"repository":source_url,"commit":commit,"license":license_id,
            "official":False,"distribution_approved":False}

def build_java(source,output,platform_jar,r8_jar,tools,source_url,commit,license_id,authorized=False,key_root=None):
    if not authorized: raise ValueError("Explicit reviewed-source authorization required")
    source=pathlib.Path(source).resolve()
    if not (source/"AndroidManifest.xml").is_file() or not (source/"src").is_dir() or (source/"src").is_symlink():
        raise ValueError("Expected simple Java project with root manifest and src/")
    if (source/"AndroidManifest.xml").is_symlink(): raise ValueError("Manifest symlink forbidden")
    with tempfile.TemporaryDirectory(prefix="openstore-java-") as t:
        project=pathlib.Path(t)
        shutil.copyfile(source/"AndroidManifest.xml",project/"AndroidManifest.xml")
        _copy_tree(source/"src",project/"src",{".java"})
        for name in ("res","assets"):
            if (source/name).is_symlink(): raise ValueError("Source directory symlink forbidden")
            if (source/name).is_dir(): _copy_tree(source/name,project/name)
        for filename in ("LICENSE","LICENSE.txt","LICENSE.md","COPYING"):
            candidate=source/filename
            if candidate.is_file() and not candidate.is_symlink():
                shutil.copyfile(candidate,project/"LICENSE");break
        return _build(project,output,platform_jar,r8_jar,tools,source_url,commit,license_id,key_root)
