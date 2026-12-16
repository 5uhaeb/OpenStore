import tempfile,unittest
from pathlib import Path
from repo2app.web_android import build_web,JAVA
from repo2app.direct_cli import convert
class WebAndroidTests(unittest.TestCase):
    def test_consent(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):build_web(d,d,d,d,d,"https://github.com/acme/app","a"*40,"MIT","com.example.app","Demo")
    def test_identity(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):build_web(d,d,d,d,d,"https://github.com/acme/app","a"*40,"MIT","invalid;","Demo",True)
    def test_wrapper_no_bridge(self):
        self.assertNotIn("addJavascriptInterface",JAVA)
        self.assertIn("setAllowFileAccess(false)",JAVA)
    def test_cli_consent(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):convert("https://github.com/acme/app","a"*40,"MIT","android-web",d,d,d,d)
