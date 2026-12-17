import pytest, subprocess, shutil
from repo2app.live_sources import normalize_live_sources, ROUTES_JAVA
from repo2app.web_android import build_web

def test_sources():
    assert normalize_live_sources(None)==[]
    assert normalize_live_sources(['usgs','noaa-clouds'])==['noaa-clouds','usgs']
    for x in [[],['usgs','usgs'],['https://example.org'],['../x']]:
        with pytest.raises(ValueError):normalize_live_sources(x)

def test_generated_manifest(tmp_path,monkeypatch):
    (tmp_path/'index.html').write_text('test')
    def mock(project,*a,**kw):
        assert 'android.permission.INTERNET' in (project/'AndroidManifest.xml').read_text()
        java=project/'src/com/example/test';text=(java/'MainActivity.java').read_text()
        assert 'LiveFetch.get(uri)' in text and 'addJavascriptInterface' not in text
        assert 'setInstanceFollowRedirects(false)' in (java/'LiveFetch.java').read_text()
        return {'launchable_activity':'com.example.test.MainActivity'}
    monkeypatch.setattr('repo2app.web_android._build',mock)
    build_web(tmp_path,tmp_path/'x.apk',tmp_path/'android-35/android.jar',tmp_path,tmp_path,'https://github.com/a/b','a'*40,'MIT','com.example.test','Test',True,live_sources=['usgs'])

@pytest.mark.skipif(not shutil.which('javac'),reason='javac unavailable')
def test_route_guard(tmp_path):
    (tmp_path/'LiveRoutes.java').write_text(ROUTES_JAVA.replace('package APP_PACKAGE;',''))
    (tmp_path/'Probe.java').write_text('class Probe {public static void main(String[] a){for(String s:a)System.out.println(LiveRoutes.url(s));}}')
    subprocess.run(['javac','LiveRoutes.java','Probe.java'],cwd=tmp_path,check=True)
    lines=subprocess.check_output(['java','Probe','/__r2a_live/quakes','/__r2a_live/air/50/0','/__r2a_live/air/51/0','/__r2a_live/weather/91/0','/__r2a_live/weather/10/181','/__r2a_live/weather/0/0','/__r2a_live/https://evil.example'],cwd=tmp_path,text=True).splitlines()
    lines=[s for s in lines if not s.startswith('[')]
    assert lines[0].startswith('https://earthquake.usgs.gov/') and lines[1].startswith('https://api.adsb.lol/')
    assert lines[2:5]==['null']*3 and lines[5].startswith('https://api.open-meteo.com/') and lines[6]=='null'
