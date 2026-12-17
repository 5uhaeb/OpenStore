import json
from repo2app.frameworks.web import plan_web

def test_large_fullstack_vite_is_not_static(tmp_path):
    (tmp_path/"package.json").write_text(json.dumps({"dependencies":{"vue":"3.0.0","vite":"7.0.0"},"scripts":{"build":"vite build"}}))
    (tmp_path/"package-lock.json").write_text('{"lockfileVersion":3}')
    (tmp_path/"index.html").write_text("<html></html>")
    (tmp_path/"server").mkdir()
    (tmp_path/"server/plugin.js").write_text("export const p={configurePreviewServer(server){server.middlewares.use(fn)}};")
    (tmp_path/"large.test.mjs").write_text("x"*650000)
    report=plan_web(tmp_path)
    assert report.status=="blocked" and any(i.code=="backend-required" for i in report.issues)
