"""Bounded read-only source inventory: proposals, never automatic equivalence.
No execution, network access, secrets, arbitrary provider URLs, or source edits.
"""
import re
import os
from pathlib import Path
from urllib.parse import urlsplit
from .provider_contracts import candidates

MAX_FILES=12000
MAX_TEXT=512*1024
MAX_SCAN=32*1024*1024
SKIP={".git","node_modules","dist","build","vendor","coverage","tests","test","__tests__",".venv","__pycache__"}
EXT={".js",".mjs",".cjs",".ts",".jsx",".tsx",".vue",".svelte",".html"}
KEYS={"ArrowUp":"DPAD_UP","ArrowDown":"DPAD_DOWN","ArrowLeft":"DPAD_LEFT","ArrowRight":"DPAD_RIGHT"," ":"SPACE","Space":"SPACE","Spacebar":"SPACE","Enter":"ENTER","Escape":"ESCAPE","Tab":"TAB"}
LEGACY={37:"DPAD_LEFT",38:"DPAD_UP",39:"DPAD_RIGHT",40:"DPAD_DOWN",32:"SPACE",13:"ENTER",27:"ESCAPE",9:"TAB"}
DOMAINS={
 "earthquake.usgs.gov":("earthquake_events",),
 "nowcoast.noaa.gov":("infrared_imagery","radar_reflectivity"),
 "api.open-meteo.com":("point_weather","point_elevation"),
 "air-quality-api.open-meteo.com":("point_air_quality",),
 "marine-api.open-meteo.com":("ocean_wave_conditions",),
}
EVENT=re.compile(r"\b(?:keydown|keyup|keypress|onkeydown|onkeyup|onkeypress)\b",re.I)
KEY=re.compile(r"""\.(?:key|code)\s*(?:===|==|!==|!=)\s*(['"])([^'"\r\n]{1,20})\1""")
CODE=re.compile(r"\.(?:keyCode|which)\s*(?:===|==)\s*(\d{1,3})\b")
URL=re.compile(r"https://[a-zA-Z0-9.-]+(?::\d{1,5})?(?:/[^\s'\"<>\x60]*)?")
ENV=re.compile(r"(?:process\.env\.|import\.meta\.env\.)([A-Z][A-Z0-9_]{1,100})\b")
MIDDLEWARE=re.compile(r"\bconfigure(?:Preview)?Server\b|\bserver\.middlewares\b|\b(?:app|server)\.(?:listen|use|route)\s*\(")
def android_key(k):
    if k in KEYS:return KEYS[k]
    if re.fullmatch(r"Key[A-Z]",k):return k[-1]
    if re.fullmatch(r"Digit[0-9]",k):return k[-1]
    if re.fullmatch(r"[a-zA-Z0-9]",k):return k.upper()
    return None
def legacy_key(number):
    if number in LEGACY:return LEGACY[number]
    if 48<=number<=57 or 65<=number<=90:return chr(number)
    return None

def discover(root):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():raise ValueError("regular source directory required")
    keys={}; hosts={}; env=set(); backend=[]; touch=[]; skipped=0; count=0; total=0; complete=True
    for directory,dirs,names in os.walk(root,followlinks=False):
        dirs[:]=sorted(d for d in dirs if d not in SKIP and not d.startswith(".") and not (Path(directory)/d).is_symlink())
        for name in sorted(names):
            p=Path(directory)/name
            if p.suffix.lower() not in EXT or p.is_symlink() or name.startswith(".") or re.search(r"\.(?:test|spec)\.",name):continue
            count+=1
            if count>MAX_FILES:complete=False;break
            if p.stat().st_size>MAX_TEXT:skipped+=1;complete=False;continue
            total+=p.stat().st_size
            if total>MAX_SCAN:complete=False;break
            try:s=p.read_text(encoding="utf-8")
            except UnicodeError:skipped+=1;complete=False;continue
            path=p.relative_to(root).as_posix()
            if re.search(r"\b(?:touchstart|touchmove|touchend|pointerdown|pointermove|pointerup)\b",s,re.I):
                touch.append(path)
            if EVENT.search(s):
                for m in KEY.finditer(s):
                    k=android_key(m[2])
                    if k:keys.setdefault(k,set()).add(path)
                for m in CODE.finditer(s):
                    k=legacy_key(int(m[1]))
                    if k:keys.setdefault(k,set()).add(path)
                # Numeric object maps indexed by event.which/keyCode, a common
                # legacy browser game idiom. Only bounded literal objects.
                for m in re.finditer(r"\b(?:var|let|const)\s+([A-Za-z_$][\w$]*)\s*=\s*\{([^{}]{1,4096})\}",s):
                    if not re.search(r"\b"+re.escape(m[1])+r"\s*\[\s*[A-Za-z_$][\w$]*\.(?:which|keyCode)\s*\]",s):continue
                    body=re.sub(r"//[^\n]*|/\*[\s\S]*?\*/","",m[2])
                    for code in re.findall(r"(?:^|,)\s*(\d{1,3})\s*:",body):
                        k=legacy_key(int(code))
                        if k:keys.setdefault(k,set()).add(path)
            env.update(ENV.findall(s))
            if MIDDLEWARE.search(s) and (path.startswith(("server/","api/","src/server/")) or path in ("server.js","server.mjs","app.js","index.js","vite.config.js","vite.config.ts")):
                backend.append(path)
            for m in URL.finditer(s):
                try:u=urlsplit(m[0]);host=u.hostname
                except ValueError:continue
                if not host or len(host)>253 or u.username or u.password:continue
                if host not in hosts and len(hosts)>=512:complete=False;continue
                # Only hostname, never query, credentials, path, or literal values.
                hosts.setdefault(host,set()).add(path)
        if count>MAX_FILES or total>MAX_SCAN:break
    proposals=[]
    for host,locations in sorted(hosts.items()):
        caps=DOMAINS.get(host,())
        proposals.append({"host":host,"files":sorted(locations)[:8],"capabilities":list(caps),"provider_candidates":sorted({p.id for c in caps for p in candidates(c)}),"status":"review-required" if caps else "unmapped"})
    return {"complete_scan":complete,"files_scanned":min(count,MAX_FILES),"oversize_or_unreadable":skipped,"bytes_scanned":total,"keyboard_candidates":[{"key":k,"files":sorted(v)[:8],"status":"review-required"} for k,v in sorted(keys.items())],"backend_indicators":sorted(set(backend))[:100],"existing_touch_indicators":sorted(set(touch))[:100],"environment_names":sorted(env-{"NODE_ENV","BASE_URL","MODE","DEV","PROD","SSR"}),"external_hosts":proposals,"verification":"heuristic-only","auto_apply":False}
