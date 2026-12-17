"""Reproduce reviewed Android-only 2048 optimization. No glyph subsetting."""
import argparse, hashlib, io, json, re, subprocess
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import RecordingPen
from repo2app.platform_profile import stage_profile

def run(source,dest):
    source=Path(source);dest=Path(dest)
    manifest=json.loads(Path(__file__).with_name("2048_profile_manifest.json").read_text())
    assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=source,text=True).strip()==manifest["upstream_commit"]
    assert not subprocess.check_output(["git","status","--porcelain"],cwd=source,text=True).strip()
    html=(source/"index.html").read_text()
    html=re.sub(r'^\s*<link rel="apple-touch-startup-image"[^\n]*\n','\n',html,flags=re.M)
    html=re.sub(r'^\s*<link rel="apple-touch-icon"[^\n]*\n','\n',html,flags=re.M)
    csspath=source/"style/fonts/clear-sans.css";css=csspath.read_text();add={};reports=[]
    for f in sorted(csspath.parent.glob("*.woff")):
        with TTFont(f,recalcTimestamp=False) as orig:
            buf=io.BytesIO();orig.flavor="woff2";orig.save(buf);data=buf.getvalue()
        with TTFont(f) as old, TTFont(io.BytesIO(data)) as new:
            assert old.getBestCmap()==new.getBestCmap()
            assert old.getGlyphOrder()==new.getGlyphOrder()
            assert old["hmtx"].metrics==new["hmtx"].metrics
            ga,gb=old.getGlyphSet(),new.getGlyphSet()
            for name in old.getGlyphOrder():
                pa,pb=RecordingPen(),RecordingPen();ga[name].draw(pa);gb[name].draw(pb);assert pa.value==pb.value
            reports.append({"font":f.name,"glyphs":len(old.getGlyphOrder()),"original_bytes":f.stat().st_size,"woff2_bytes":len(data)})
        rel=f.with_suffix(".woff2").relative_to(source).as_posix()
        assert hashlib.sha256(data).hexdigest()==manifest["add"][rel],"Use recorded FontTools/Brotli versions"
        add[rel]=data;stem=f.stem
        pattern=r'    src: url\("'+re.escape(stem)+r'\.eot"\);\s*src: url\("'+re.escape(stem)+r'\.eot\?\#iefix"\) format\("embedded-opentype"\),\s*url\("'+re.escape(stem)+r'\.svg#[^"]+"\) format\("svg"\),\s*url\("'+re.escape(stem)+r'\.woff"\) format\("woff"\);'
        css,n=re.subn(pattern,'    src: url("'+stem+'.woff2") format("woff2");',css);assert n==1
    replace={"index.html":(manifest["replace"]["index.html"],html.encode()),"style/fonts/clear-sans.css":(manifest["replace"]["style/fonts/clear-sans.css"],css.encode())}
    result=stage_profile(source,dest,remove=manifest["remove"],replace=replace,add=add,approved=True)
    assert all((dest/f.relative_to(source)).read_bytes()==f.read_bytes() for f in (source/"js").glob("*.js"))
    return {"profile":result,"fonts":reports}

if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("source");a.add_argument("dest");args=a.parse_args()
    print(json.dumps(run(args.source,args.dest),indent=2))
