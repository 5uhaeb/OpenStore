from pathlib import Path
import pytest
from repo2app import android_alpha as alpha
from repo2app.frameworks.contracts import BuildPlan
from repo2app.frameworks.recovery import classify_failure
from repo2app.core import RepoError

def test_deferred(monkeypatch,tmp_path):
    monkeypatch.setattr(alpha,"validate_source",lambda *a:None)
    monkeypatch.setattr(alpha,"detect",lambda *a:("flutter","android-gradle"))
    result=alpha.plan_android_checkout(tmp_path,"https://github.com/a/b","a"*40,"MIT","android-gradle")
    assert result.status=="blocked"
    assert result.issues[0].code=="cross-platform-deferred"

def test_native_plan(monkeypatch,tmp_path):
    monkeypatch.setattr(alpha,"validate_source",lambda *a:None)
    monkeypatch.setattr(alpha,"detect",lambda *a:("android-gradle",))
    monkeypatch.setattr(alpha,"plan",lambda *a,**kw:BuildPlan("android-gradle","native"))
    assert alpha.plan_android_checkout(tmp_path,"https://github.com/a/b","a"*40,"MIT").kind=="native"

def test_recovery():
    r=classify_failure("JdkImageTransform: jmod --module-version Cgroup memory controller warning",BuildPlan("android-gradle","native"))
    assert r.action=="clean-jvm-version" and not r.changes_source

def test_auth(tmp_path):
    with pytest.raises(RepoError,match="authorization"):
        alpha.build_android_checkout(tmp_path,"https://github.com/a/b","a"*40,"MIT",None,output=tmp_path/"a.apk",platform="p",r8="r",tools="t",package="a.b",name="a",key_root="k")
