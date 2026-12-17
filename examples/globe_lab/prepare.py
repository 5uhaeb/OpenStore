"""Prepare a pinned Cesium runtime for the Globe Lab example; no upstream scripts."""
import base64, hashlib, shutil, tarfile, tempfile, urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent
URL="https://registry.npmjs.org/cesium/-/cesium-1.138.0.tgz"
DIGEST="YX7Ttd4LzAxunuzcKPyOCQa+BPc2RmenqnkM5uZkk/GVwor724bd+F3kdVP4IyMbTgxFkchXuX2Aa8L1Y0/ZxA=="
def prepare(output):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=False)
    for f in ROOT.iterdir():
        if f.is_file() and f.name not in {"prepare.py","README.md"}:shutil.copy2(f,output/f.name)
    with tempfile.TemporaryDirectory() as t:
        archive=Path(t)/"cesium.tgz"
        with urllib.request.urlopen(URL,timeout=60) as response,archive.open("wb") as out:
            data=response.read(32*1024*1024+1)
            if len(data)>32*1024*1024:raise ValueError("Cesium package exceeds bound")
            out.write(data)
        if hashlib.sha512(data).digest()!=base64.b64decode(DIGEST):raise ValueError("Cesium integrity mismatch")
        with tarfile.open(archive) as z:
            total=0
            for m in z.getmembers():
                prefix="package/Build/Cesium/"
                if not m.isfile() or not m.name.startswith(prefix):continue
                rel=Path(m.name[len(prefix):])
                if rel.is_absolute() or ".." in rel.parts:raise ValueError("Unsafe vendor path")
                if rel.name in {"index.cjs","index.js"}:continue
                total+=m.size
                if total>32*1024*1024:raise ValueError("Cesium expansion limit")
                dst=output/"cesium"/rel;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(z.extractfile(m).read())
            for src,dst in [("package/LICENSE.md","cesium-LICENSE.txt"),("package/ThirdParty.json","cesium-third-party.json"),("package/ThirdParty.extra.json","cesium-third-party-extra.json")]:
                (output/dst).write_bytes(z.extractfile(src).read())
    return output
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("output");print(prepare(p.parse_args().output))
