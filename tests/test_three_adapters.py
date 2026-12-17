import json,pytest,subprocess,shutil
from repo2app.touch_controls import normalize_controls,java_controls,JAVA
from repo2app.frameworks.fullstack import plan_fullstack,https_origin
from repo2app.frameworks.hosted_android import build_hosted
from repo2app.provider_contracts import candidates,substitution_status
from repo2app.live_sources import ROUTES_JAVA,normalize_live_sources

def test_optin_repeat():
    profile=[[{"label":"Left","key":"DPAD_LEFT","repeat":True},{"label":"Start","key":"ENTER"}]]
    assert normalize_controls(profile)==profile
    assert "new boolean[]{true,false}" in java_controls(profile)
    assert "handler.removeCallbacks" in JAVA and "ACTION_CANCEL" in JAVA
    with pytest.raises(ValueError):normalize_controls([[{"label":"A","key":"A","repeat":"yes"}]])

@pytest.mark.parametrize("bad",["http://example.org","https://a.example/path","https://user@a.example","https://a.example:81","https://a.example?x=y"])
def test_origin_rejects(bad):
    with pytest.raises(ValueError):https_origin(bad)

def test_fullstack_plan(tmp_path):
    (tmp_path/"package.json").write_text(json.dumps({"scripts":{"start":"node server.js","build":"vite build"},"engines":{"node":">=24"}}))
    (tmp_path/"package-lock.json").write_text('{"lockfileVersion":3}')
    result=plan_fullstack(tmp_path,"https://example.org/",build_script="build",env_names=["API_KEY"])
    assert result.status=="ready" and result.kind=="fullstack"
    assert result.metadata["start_argv"]==["npm","run","start"]
    assert not result.metadata["deployment_verified"]
    assert "--ignore-scripts" in result.commands[0].argv
    assert plan_fullstack(tmp_path,"https://example.org",start_script="absent").status=="blocked"

def test_hosted_generation(tmp_path,monkeypatch):
    def check(project,*args,**kwargs):
        manifest=(project/"AndroidManifest.xml").read_text()
        java=(project/"src/com/example/app/MainActivity.java").read_text()
        assert "https://example.org" in java and "h.cancel()" in java
        assert "addJavascriptInterface" not in java and 'usesCleartextTraffic="false"' in manifest
        assert "android.permission.INTERNET" in manifest
        return {"structurally_valid":True}
    monkeypatch.setattr("repo2app.frameworks.hosted_android._build",check)
    result=build_hosted(tmp_path/"x.apk","p","r","t","https://github.com/a/b","a"*40,"MIT","com.example.app","App","https://example.org",authorized=True)
    assert result["requires_backend"] and not result["device_verified"]

def test_substitution_not_equivalent_by_default():
    assert candidates("ocean_wave_conditions")[0].id=="marine-preview"
    assert substitution_status("marine-preview","live_ship_tracking")=="incompatible"
    assert substitution_status("marine-preview","ocean_wave_conditions")=="candidate"
    assert substitution_status("marine-preview","ocean_wave_conditions",equivalent_test=True,license_cleared=True,device_tested=True)=="verified"

@pytest.mark.skipif(not shutil.which("javac"),reason="javac unavailable")
def test_new_fixed_routes(tmp_path):
    (tmp_path/"LiveRoutes.java").write_text(ROUTES_JAVA.replace("package APP_PACKAGE;",""))
    (tmp_path/"Probe.java").write_text("class Probe { public static void main(String[] a){for(String s:a)System.out.println(LiveRoutes.url(s));}}")
    subprocess.run(["javac","LiveRoutes.java","Probe.java"],cwd=tmp_path,check=True)
    paths=["/__r2a_live/radar","/__r2a_live/air-quality/40/-74","/__r2a_live/marine/36/-122","/__r2a_live/elevation/40/-74","/__r2a_live/elevation/91/0","/__r2a_live/elevation/0/181"]
    rows=subprocess.check_output(["java","Probe",*paths],cwd=tmp_path,text=True).splitlines()
    rows=[s for s in rows if not s.startswith("[")]
    assert rows[0].startswith("https://nowcoast.noaa.gov/")
    assert rows[1].startswith("https://air-quality-api.open-meteo.com/")
    assert rows[2].startswith("https://marine-api.open-meteo.com/")
    assert rows[3].startswith("https://api.open-meteo.com/v1/elevation")
    assert rows[4:]==["null","null"]
