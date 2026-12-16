"""Bounded, advisory review of packaged web assets; never executes source."""
import argparse
import json
import re
import zipfile
from html.parser import HTMLParser
from pathlib import PurePosixPath
from urllib.parse import urlsplit, unquote
import posixpath

PREFIX = "assets/www/"
MAX_SCAN = 16 * 1024 * 1024

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.viewport = False
        self.refs = []
        self.controls = 0
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and (a.get("name") or "").lower() == "viewport":
            self.viewport = True
        if tag in {"button", "input", "select", "textarea"} or a.get("role") == "button":
            self.controls += 1
        if tag in {"script", "img", "audio", "video", "source", "iframe", "embed", "track", "input"}:
            if a.get("src"):
                self.refs.append(a["src"])
        if tag == "link" and a.get("href") and set((a.get("rel") or "").lower().split()) & {"stylesheet", "icon", "preload", "modulepreload", "manifest"}:
            self.refs.append(a["href"])

def review_apk(path):
    with zipfile.ZipFile(path) as z:
        names = {n[len(PREFIX):] for n in z.namelist() if n.startswith(PREFIX) and not n.endswith("/")}
        if not names:
            raise ValueError("No R2A static web assets")
        external, missing, no_viewport, scanned, skipped = set(), set(), [], [], []
        keyboard = pointer = controls = False
        total = 0
        for n in sorted(names):
            ext = PurePosixPath(n).suffix.lower()
            if ext not in {".js", ".mjs", ".html", ".htm", ".css"}:
                continue
            size = z.getinfo(PREFIX+n).file_size
            if total+size > MAX_SCAN or size > 2*1024*1024:
                skipped.append(n)
                continue
            total += size
            s = z.read(PREFIX+n).decode("utf-8", errors="replace")
            scanned.append(n)
            if ext != ".css":
                keyboard |= bool(re.search(r"\b(?:keydown|keyup|keypress|keyCode|whichKey)\b", s, re.I))
                pointer |= bool(re.search(r"\b(?:touchstart|touchend|touchmove|pointerdown|pointerup|pointermove)\b", s, re.I))
            refs = []
            if ext in {".html", ".htm"}:
                h = Page()
                h.feed(s)
                if not h.viewport:
                    no_viewport.append(n)
                controls |= h.controls > 0
                refs = h.refs
            if ext == ".css":
                refs = [m.group(1).strip(" '\"") for m in re.finditer(r"url\(\s*([^)]+)\)", s, re.I)]
                refs += [m.group(1) for m in re.finditer(r"@import\s+['\"]([^'\"]+)['\"]", s, re.I)]
            for ref in refs:
                try:
                    u = urlsplit(ref)
                except ValueError:
                    continue
                if u.scheme in {"http", "https"} or u.netloc:
                    # Avoid echoing query strings, which can contain credentials.
                    external.add((u.hostname or "")+u.path)
                elif not u.scheme and u.path:
                    target = posixpath.normpath(posixpath.join(posixpath.dirname(n),unquote(u.path))) if not u.path.startswith("/") else posixpath.normpath(unquote(u.path).lstrip("/"))
                    if target not in names and target+"/index.html" not in names:
                        missing.add(n+": "+target)
        flags = []
        if external: flags.append("external-resources-blocked-by-offline-wrapper")
        if missing: flags.append("missing-local-resource")
        if no_viewport: flags.append("missing-viewport")
        if keyboard and not pointer: flags.append("keyboard-input-needs-mobile-review")
        if skipped: flags.append("partial-scan")
        return {"status":"advisory-only","flags":flags,"external_resources":sorted(external)[:100],
                "missing_resources":sorted(missing)[:100],"pages_without_viewport":no_viewport[:100],
                "keyboard_evidence":keyboard,"touch_or_pointer_evidence":pointer,"html_controls":controls,
                "scanned_files":len(scanned),"skipped_files":len(skipped),
                "limitations":"Static heuristic; dynamic requests, CSS semantics and actual touch behavior are not verified."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("apk")
    print(json.dumps(review_apk(p.parse_args().apk),indent=2))

if __name__ == "__main__":
    main()
