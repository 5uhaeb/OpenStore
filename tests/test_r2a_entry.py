import pytest
from r2a import plan_paths, default_package, plan, main
from repo2app.core import RepoError

def test_static():
    assert plan_paths({"index.html", "game.js"})["route"] == "android-web"

def test_native():
    assert plan_paths({"AndroidManifest.xml", "src/Main.java"})["route"] == "android-java"

def test_gradle():
    assert plan_paths({"settings.gradle", "gradlew", "app/src/main/AndroidManifest.xml", "index.html"})["status"] == "needs-isolated-framework-build"

def test_flutter():
    assert plan_paths({"pubspec.yaml", "lib/main.dart", "index.html"})["status"] == "needs-isolated-framework-build"

def test_vite_not_mistaken_for_static():
    assert plan_paths({"package.json", "index.html", "src/main.jsx"})["status"] == "review-web-root-or-build"

def test_nested_output_requires_selection():
    paths = {"package.json", "dist/index.html", "dist/assets/app.js"}
    assert plan_paths(paths)["candidate_roots"] == ["dist"]
    assert plan_paths(paths, "dist")["web_root"] == "dist"

@pytest.mark.parametrize("root", ["../dist", "/dist", "dist/..", "dist//a", ".git"])
def test_invalid_root(root):
    with pytest.raises(RepoError):
        plan_paths({"index.html"}, root)

def test_explicit_source_package_rejected():
    with pytest.raises(RepoError):
        plan_paths({"package.json", "index.html"}, ".")

def test_identity():
    assert default_package("https://github.com/Owner/My-App") == default_package("https://github.com/owner/my-app.git")
    assert default_package("https://github.com/owner/my-app") != default_package("https://github.com/other/my-app")

def test_authorization_required(capsys):
    assert main(["build", "https://github.com/a/b", "--commit", "a"*40, "--license", "MIT"]) == 2
    assert "--authorized" in capsys.readouterr().err

def test_pinned_plan(monkeypatch):
    import r2a
    def tree(session, route):
        assert route == "/repos/a/b/git/trees/" + "a"*40 + "?recursive=1"
        return {"tree": [{"type": "blob", "path": "index.html", "mode": "100644"}]}
    monkeypatch.setattr(r2a, "_json", tree)
    assert plan("https://github.com/a/b", "a"*40, "MIT")["route"] == "android-web"

def test_symlink_rejected(monkeypatch):
    import r2a
    monkeypatch.setattr(r2a, "_json", lambda *a: {"tree": [{"type": "blob", "path": "index.html", "mode": "120000"}]})
    with pytest.raises(RepoError):
        plan("https://github.com/a/b", "a"*40, "MIT")


def test_build_includes_mobile_review(monkeypatch, tmp_path, capsys):
    import r2a
    import json
    monkeypatch.setattr(r2a,"plan",lambda *a: {"status":"direct","route":"android-web"})
    monkeypatch.setattr(r2a,"convert",lambda *a,**k: {"artifact":{"sha256":"b"*64},"cache_hit":True})
    def review(p):
        assert p == tmp_path/"artifacts"/("b"*64)
        return {"status":"advisory-only","flags":[]}
    monkeypatch.setattr(r2a,"review_apk",review)
    assert main(["build","https://github.com/a/b","--commit","a"*40,"--license","MIT","--authorized","--platform","p","--r8","r","--tools","t","--workdir",str(tmp_path)])==0
    assert json.loads(capsys.readouterr().out)["mobile_review"]["status"]=="advisory-only"
