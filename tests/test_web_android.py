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

    def test_nested_root(self):
        from repo2app.web_android import resolve_web_root
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"demo").mkdir()
            self.assertEqual(resolve_web_root(root,"demo"),root/"demo")
            (root/"link").symlink_to(root/"demo",target_is_directory=True)
            for invalid in ("../demo","/demo","demo/../demo","link","demo//x"):
                with self.assertRaises(ValueError):resolve_web_root(root,invalid)
    def test_target_sdk_validation(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError,"target SDK"):
                build_web(d,d,d,d,d,"https://github.com/acme/app","a"*40,"MIT","com.example.app","Demo",True,target_sdk=99)
