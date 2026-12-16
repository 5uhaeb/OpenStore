import zipfile
from repo2app.mobile_review import review_apk
import pytest

def make(tmp_path, files):
    p=tmp_path/"app.apk"
    with zipfile.ZipFile(p,"w") as z:
        for n,s in files.items(): z.writestr("assets/www/"+n,s)
    return p

def test_external_keyboard_and_missing(tmp_path):
    p=make(tmp_path,{"index.html":'<script src="https://cdn.example.com/a.js?secret=1"></script><script src="/game.js"></script><img src="missing.png">',"game.js":"document.addEventListener('keydown', fn)"})
    r=review_apk(p)
    assert r["external_resources"]==["cdn.example.com/a.js"]
    assert r["missing_resources"]==["index.html: missing.png"]
    assert set(r["flags"])=={"external-resources-blocked-by-offline-wrapper","missing-local-resource","missing-viewport","keyboard-input-needs-mobile-review"}

def test_touch_and_css(tmp_path):
    p=make(tmp_path,{"index.html":'<meta name="viewport" content="width=device-width"><link rel="stylesheet" href="style.css"><button>OK</button>',"style.css":"body{background:url(/x.png)}","x.png":"image","app.js":"window.addEventListener('pointerdown',fn)"})
    r=review_apk(p)
    assert r["flags"]==[]
    assert r["html_controls"] and r["touch_or_pointer_evidence"]

def test_no_assets(tmp_path):
    p=make(tmp_path,{})
    with pytest.raises(ValueError): review_apk(p)
