"""Package an authorized, already-built static web directory as an offline PWA.

Does not execute JavaScript or dependency installation on the build host.
The caller must choose a trusted, browser-ready directory and review licensing.
"""
import hashlib
import json
import pathlib
import re
import zipfile

from .core import RepoError

LIMIT = 64 * 1024 * 1024
COUNT = 3000
EXCLUDED = {".git", "node_modules", ".env", ".github", "__pycache__"}
BLOCKED = {".pem", ".key", ".jks", ".keystore", ".p12", ".pfx"}
MANAGED = {"openstore-manifest.webmanifest", "openstore-sw.js",
           "openstore-register.js", "openstore-icon.svg", "openstore-provenance.json"}


def package_static(source, output, name, source_url, commit, license_id):
    root = pathlib.Path(source).resolve()
    output = pathlib.Path(output).resolve()
    if not root.is_dir() or not (root / "index.html").is_file():
        raise RepoError("Choose a browser-ready static directory containing index.html.")
    if output.is_relative_to(root):
        raise RepoError("Output must be outside the source directory.")
    if not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise RepoError("A full source commit SHA is required.")
    if not isinstance(name, str) or not name.strip() or len(name) > 100:
        raise RepoError("Invalid application name.")
    from .core import parse_repo_url, REDISTRIBUTABLE
    parse_repo_url(source_url)
    if license_id not in REDISTRIBUTABLE:
        raise RepoError("Redistribution license requires manual review.")
    files = {}
    total = 0
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if any(part in EXCLUDED or part.startswith(".env") for part in rel.parts):
            continue
        if p.is_symlink():
            raise RepoError("Symbolic links are not supported.")
        if not p.is_file():
            continue
        key = rel.as_posix()
        if p.suffix.lower() in BLOCKED or key in MANAGED:
            raise RepoError("Sensitive or reserved file in static source.")
        size = p.stat().st_size
        total += size
        if total > LIMIT or len(files) >= COUNT:
            raise RepoError("Static package exceeds size or file limit.")
        files[key] = p.read_bytes()
    html = files["index.html"].decode("utf-8")
    if not re.search(r"</head\s*>", html, re.I):
        raise RepoError("HTML must contain a closing head element.")
    # No inline scripts: registration is a separate generated asset.
    snippet = ('<link rel="manifest" href="./openstore-manifest.webmanifest">'
               '<script defer src="./openstore-register.js"></script>')
    files["index.html"] = re.sub(r"</head\s*>", lambda m: snippet+m.group(0), html, count=1, flags=re.I).encode()
    files["openstore-manifest.webmanifest"] = json.dumps({
        "name": name, "short_name": name[:30], "start_url": "./index.html",
        "scope": "./", "display": "standalone", "background_color": "#ffffff",
        "theme_color": "#2545ff",
        "icons": [{"src":"./openstore-icon.svg","sizes":"any","type":"image/svg+xml"}]
    }, sort_keys=True).encode()
    files["openstore-icon.svg"] = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 192 192"><rect width="192" height="192" rx="36" fill="#2545ff"/><path d="M52 55h88v82H52z" fill="white"/><path d="m83 72 40 24-40 24z" fill="#2545ff"/></svg>'
    files["openstore-register.js"] = b'if("serviceWorker" in navigator) navigator.serviceWorker.register("./openstore-sw.js").catch(console.error);'
    provenance = {"source":source_url,"commit":commit,"license":license_id,
                  "type":"pwa-static","official":False,"verification":"unreviewed"}
    files["openstore-provenance.json"] = json.dumps(provenance, sort_keys=True).encode()
    # Only cache same-origin files that were actually packaged; no cross-origin requests.
    fingerprint = hashlib.sha256(b"".join(k.encode()+b"\0"+hashlib.sha256(v).digest() for k,v in sorted(files.items()))).hexdigest()[:20]
    assets = json.dumps(["./"+k for k in sorted(files)])
    files["openstore-sw.js"] = (
        "const CACHE='openstore-"+fingerprint+"';const ASSETS="+assets+";"
        "self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(ASSETS))));"
        "self.addEventListener('fetch',e=>{if(e.request.method==='GET'&&"
        "new URL(e.request.url).origin===self.location.origin){"
        "e.respondWith(caches.open(CACHE).then(c=>c.match(e.request)).then(r=>r||fetch(e.request)));}});"
    ).encode()
    output.parent.mkdir(parents=True, exist_ok=True)
    # Fixed timestamps make equivalent packages reproducible.
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for k,v in sorted(files.items()):
            info = zipfile.ZipInfo(k, (2020,1,1,0,0,0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info,v)
    return {**provenance,"status":"packaged-unverified","bytes":output.stat().st_size,
            "sha256":hashlib.sha256(output.read_bytes()).hexdigest(),"files":len(files)}
