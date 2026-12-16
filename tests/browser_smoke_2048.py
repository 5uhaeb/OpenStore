"""Opt-in real 2048 browser/offline benchmark. Run on a disposable test host.
Requires playwright and Chromium. Only use the reviewed pinned benchmark.
"""
import functools
import http.server
import pathlib
import tempfile
import threading
import zipfile
import json
from playwright.sync_api import sync_playwright
from repo2app.convert import convert_static
from repo2app.artifact_store import inspect_archive

def main():
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d)
        result=convert_static("https://github.com/gabrielecirulli/2048",
            "478b6ec346e3787f589e4af751378d06ded4cbbc","MIT","2048",p/"output",True)
        archive=p/"output"/"artifacts"/result["sha256"]
        inspect_archive(archive,"pwa")
        site=p/"site";site.mkdir()
        with zipfile.ZipFile(archive) as z:
            z.extractall(site)
        server=http.server.ThreadingHTTPServer(("127.0.0.1",0),
            functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(site)))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        url=f"http://127.0.0.1:{server.server_port}/index.html"
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch()
                context=browser.new_context()
                page=context.new_page()
                errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.goto(url)
                page.evaluate("navigator.serviceWorker.ready")
                page.reload()
                page.wait_for_function("navigator.serviceWorker.controller !== null")
                assert page.title()=="2048"
                assert page.locator(".tile").count()>=2
                before=page.evaluate("localStorage.getItem('gameState')")
                # At least one legal move on a two-tile initial board.
                for key in ("ArrowLeft","ArrowDown","ArrowRight","ArrowUp"):
                    page.keyboard.press(key)
                    page.wait_for_timeout(150)
                    if page.evaluate("localStorage.getItem('gameState')")!=before:
                        break
                assert page.evaluate("localStorage.getItem('gameState')")!=before,"No game state change"
                context.set_offline(True)
                page.reload(wait_until="load")
                assert page.title()=="2048"
                assert page.locator(".tile").count()>=2
                assert not errors,errors
                print(json.dumps({"browser":browser.version,"sha256":result["sha256"],
                      "runtime":"pass","keyboard":"pass","offline_reload":"pass",
                      "javascript_errors":len(errors),"standalone_install":"not-tested"}))
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
if __name__=="__main__":
    main()
