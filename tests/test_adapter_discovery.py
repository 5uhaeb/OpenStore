from repo2app.adapter_discovery import discover
def test_candidates_not_auto_applied(tmp_path):
    (tmp_path/"app.js").write_text("""window.addEventListener('keydown',e=>{if(e.key==='ArrowLeft'||e.code==='KeyQ'||e.keyCode===32)go();});const a=fetch('https://api.open-meteo.com/v1/forecast?key=not-a-real-secret');const k=process.env.API_KEY;""")
    (tmp_path/"server").mkdir()
    (tmp_path/"server/app.js").write_text("server.listen(3000);")
    (tmp_path/"noise.test.js").write_text("keydown; e.key==='X'; process.env.TEST_SECRET;")
    report=discover(tmp_path)
    assert {k["key"] for k in report["keyboard_candidates"]}=={"DPAD_LEFT","Q","SPACE"}
    assert report["backend_indicators"]==["server/app.js"]
    assert report["environment_names"]==["API_KEY"]
    assert report["external_hosts"][0]["provider_candidates"]==["elevation-preview","weather-preview"]
    assert "not-a-real-secret" not in str(report)
    assert not report["auto_apply"]

def test_unknown_and_no_keyboard_event(tmp_path):
    (tmp_path/"index.js").write_text("const url='https://example.org/resource'; if(e.key==='Q')x();")
    result=discover(tmp_path)
    assert not result["keyboard_candidates"]
    assert result["external_hosts"][0]["status"]=="unmapped"

def test_legacy_keymap_and_swipe_detection(tmp_path):
    (tmp_path/"input.js").write_text("""var map={38:0,39:1,40:2,37:3,87:0,65:3}; document.addEventListener('keydown',function(event){var mapped=map[event.which];if(event.which===82)restart();});document.addEventListener('touchstart',swipe);""")
    result=discover(tmp_path)
    assert {k["key"] for k in result["keyboard_candidates"]}=={"DPAD_UP","DPAD_DOWN","DPAD_LEFT","DPAD_RIGHT","W","A","R"}
    assert result["existing_touch_indicators"]==["input.js"]
    assert not result["auto_apply"]
