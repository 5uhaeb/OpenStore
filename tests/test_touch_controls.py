import pytest
from repo2app.touch_controls import normalize_controls, java_controls, JAVA
from repo2app.web_android import build_web

PROFILE=[[{"label":"Up","key":"Q"},{"label":"Down","key":"A"}],[{"label":"Start","key":"1"}]]

def test_profile():
    assert normalize_controls(None)==[]
    assert normalize_controls(PROFILE)==PROFILE
    assert "KEYCODE_Q" in java_controls(PROFILE)
    assert "KEYCODE_1" in java_controls(PROFILE)

@pytest.mark.parametrize("profile",[[], [[{"label":"bad\"","key":"A"}]], [[{"label":"Go","key":"A);"}]], [[{"label":"A","key":"A"},{"label":"B","key":"A"}]], [[{"label":"a","key":"F99"}]]])
def test_invalid(profile):
    with pytest.raises(ValueError): normalize_controls(profile)

def test_wrapper_generation(tmp_path,monkeypatch):
    (tmp_path/"index.html").write_text("<html>demo</html>")
    def check(project,*args,**kwargs):
        java=project/"src/com/example/app"
        main=(java/"MainActivity.java").read_text()
        assert "KEYCODE_Q" in main and "controls.releaseAll()" in main
        assert "setLoadWithOverviewMode(true)" in main
        assert "dispatchKeyEvent" in (java/"TouchControls.java").read_text()
        assert "android.permission.INTERNET" not in (project/"AndroidManifest.xml").read_text()
        return {"launchable_activity":"com.example.app.MainActivity"}
    monkeypatch.setattr("repo2app.web_android._build",check)
    build_web(tmp_path,tmp_path/"a.apk",tmp_path/"android-35/android.jar",tmp_path,tmp_path,"https://github.com/a/b","a"*40,"MIT","com.example.app","Demo",True,target_sdk=34,touch_controls=PROFILE)

def test_release_paths():
    assert "ACTION_CANCEL" in JAVA and "ACTION_UP" in JAVA and "releaseAll" in JAVA
