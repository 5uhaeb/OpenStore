import shutil
from repo2app.asset_dedup import deduplicate,verify_aliases
from repo2app.web_android import build_web

def test_exact_bytes_and_paths(tmp_path):
    a=tmp_path/"original";a.mkdir()
    (a/"index.html").write_text("abc")
    (a/"duplicate.js").write_text("abc")
    (a/"different.js").write_text("abd")
    b=tmp_path/"stage";shutil.copytree(a,b)
    r=deduplicate(b)
    assert r["duplicate_files"]==1 and r["duplicate_bytes"]==3
    assert verify_aliases(a,b,r["aliases"])
    assert len(list(b.iterdir()))==2

def test_optin_wrapper(tmp_path,monkeypatch):
    (tmp_path/"index.html").write_text("abc")
    (tmp_path/"copy.js").write_text("abc")
    def build(project,*a,**kw):
        import json
        alias=json.loads((project/"assets/r2a-aliases.json").read_text())
        assert len(alias)==1
        java=(project/"src/com/example/app/MainActivity.java").read_text()
        assert "aliases.optString(file,file)" in java and "ASSET_ALIAS" not in java
        assert "getAssets().open" in java
        return {"launchable_activity":"fixture.Main"}
    monkeypatch.setattr("repo2app.web_android._build",build)
    r=build_web(tmp_path,tmp_path/"x.apk",tmp_path/"android-35/android.jar",tmp_path,tmp_path,"https://github.com/a/b","a"*40,"MIT","com.example.app","App",True,dedup_assets=True)
    assert r["asset_deduplication"]["duplicate_files"]==1

def test_no_duplicate_no_runtime_index(tmp_path,monkeypatch):
    (tmp_path/"index.html").write_text("abc")
    def build(project,*a,**kw):
        assert not (project/"assets/r2a-aliases.json").exists()
        java=(project/"src/com/example/app/MainActivity.java").read_text()
        assert "aliases.optString" not in java
        return {"launchable_activity":"fixture.Main"}
    monkeypatch.setattr("repo2app.web_android._build",build)
    r=build_web(tmp_path,tmp_path/"x.apk",tmp_path/"android-35/android.jar",tmp_path,tmp_path,"https://github.com/a/b","a"*40,"MIT","com.example.app","App",True,dedup_assets=True)
    assert r["asset_deduplication"]["duplicate_files"]==0
