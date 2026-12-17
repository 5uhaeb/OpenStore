import pytest
from repo2app.frameworks.compiled_offline import stage_bundle,JAVA

def test_preserve_formats_and_manifest(tmp_path):
    source=tmp_path/"dist";source.mkdir();(source/"index.html").write_text("<html/>")
    (source/"model.glb").write_bytes(b"model")
    (source/"data.geojsonl").write_bytes(b"{}")
    (source/".vite").mkdir();(source/".vite/manifest.json").write_text("{}")
    stage=tmp_path/"assets";report=stage_bundle(source,stage)
    assert len(report)==4
    assert (stage/"www/model.glb").read_bytes()==b"model"
    assert (stage/"bundle-metadata/vite-manifest.json").read_text()=="{}"
    assert "addJavascriptInterface" not in JAVA
    assert "r.deny()" in JAVA

def test_hidden_asset_not_silently_removed(tmp_path):
    source=tmp_path/"dist";source.mkdir();(source/"index.html").write_text("test");(source/".secret").write_text("fixture")
    with pytest.raises(ValueError):stage_bundle(source,tmp_path/"assets")

def test_nested_stage_is_rejected(tmp_path):
    (tmp_path/"index.html").write_text("test")
    with pytest.raises(ValueError):stage_bundle(tmp_path,tmp_path/"nested")

def test_offline_wrapper_and_asset_digest(tmp_path,monkeypatch):
    import zipfile
    from repo2app.frameworks.compiled_offline import build_compiled_offline
    d=tmp_path/"dist";d.mkdir();(d/"index.html").write_text("test");(d/"model.glb").write_bytes(b"model")
    def build(project,output,*args,**kwargs):
        manifest=(project/"AndroidManifest.xml").read_text()
        assert "android.permission.INTERNET" not in manifest
        java=(project/"src/com/example/test/MainActivity.java").read_text()
        assert "f.startsWith(" in java and "h.cancel()" in java and "addJavascriptInterface" not in java
        with zipfile.ZipFile(output,"w") as z:
            for p in (project/"assets").rglob("*"):
                if p.is_file():z.write(p,p.relative_to(project).as_posix())
        return {"structurally_valid":True}
    monkeypatch.setattr("repo2app.frameworks.compiled_offline._build",build)
    r=build_compiled_offline(d,tmp_path/"probe.apk","platform","r8","tools","https://github.com/a/b","a"*40,"MIT","com.example.test","Test",authorized=True)
    assert r["verified_asset_count"]==2 and not r["runtime_verified"] and r["requires_backend"]
