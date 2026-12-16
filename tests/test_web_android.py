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

    def test_entry_path_validation(self):
        for entry in ("../index.html","/index.html","a//index.html","bad"+chr(92)+"index.html","a.js"):
            with tempfile.TemporaryDirectory() as d:
                with self.assertRaisesRegex(ValueError,"entry page"):
                    build_web(d,d,d,d,d,"https://github.com/acme/app","a"*40,"MIT","com.example.app","Demo",True,entry_page=entry)
    def test_navigation_and_insets_template(self):
        from repo2app.web_android import JAVA,MODERN_INSETS
        for token in ("web.canGoBack()","web.goBack()","request.hasGesture()","request.isForMainFrame()","Open external link?","Intent.CATEGORY_BROWSABLE",'LocalAssetPath.resolve'):
            self.assertIn(token,JAVA)
        self.assertIn("Type.systemBars()",MODERN_INSETS)
        self.assertIn("Type.displayCutout()",MODERN_INSETS)
        self.assertIn("Type.ime()",MODERN_INSETS)
    def test_entry_and_version_generation(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"demo").mkdir();(root/"demo/index.html").write_text("<html>demo</html>")
            platform=root/"android-35/android.jar"
            def inspect_project(project,*args,**kwargs):
                self.assertIn('HOST+"/demo/index.html"',(project/"src/com/example/app/MainActivity.java").read_text())
                self.assertIn('android:versionCode="2"',(project/"AndroidManifest.xml").read_text())
                self.assertNotIn("android.permission.INTERNET",(project/"AndroidManifest.xml").read_text())
                return {"launchable_activity":"com.example.app.MainActivity"}
            with patch("repo2app.web_android._build",side_effect=inspect_project):
                build_web(root,root/"x.apk",platform,root,root,"https://github.com/acme/app","a"*40,"MIT","com.example.app","Demo",True,target_sdk=35,entry_page="demo/index.html",version_code=2)

    def test_compat_target_uses_standard_window(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"index.html").write_text("<html>demo</html>")
            platform=root/"android-35/android.jar"
            def inspect_project(project,*args,**kwargs):
                java=(project/"src/com/example/app/MainActivity.java").read_text()
                self.assertNotIn("setDecorFitsSystemWindows",java)
                self.assertIn("OpenStore startup error (v3)",java)
                self.assertIn('getTitle()+" · v3"',java)
                self.assertIn('android:targetSdkVersion="34"',(project/"AndroidManifest.xml").read_text())
                return {"launchable_activity":"com.example.app.MainActivity"}
            with patch("repo2app.web_android._build",side_effect=inspect_project):
                build_web(root,root/"x.apk",platform,root,root,"https://github.com/acme/app","a"*40,"MIT","com.example.app","Demo",True,target_sdk=34,version_code=3)
