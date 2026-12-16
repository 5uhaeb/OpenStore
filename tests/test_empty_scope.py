import tempfile
import unittest
import json
from pathlib import Path
from unittest.mock import patch
from repo2app.adapters import plan
from repo2app.dependency_scan import npm_inventory,scan_osv
from repo2app.device_test import adb_plan,interpret_launch

class ScopeTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.p=Path(t.name)
    def put(self,name,data=""):
        f=self.p/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(data)
    def npm(self,*deps):
        self.put("package.json",json.dumps({"dependencies":{d:"1.0.0" for d in deps}}))
        self.put("package-lock.json",'{"lockfileVersion":3,"packages":{"":{},"node_modules/x":{"version":"1.0.0"}}}')
    def test_capacitor(self):
        self.npm("@capacitor/core","@capacitor/cli","@capacitor/android");self.put("android/gradlew")
        self.assertIn(("npx","--no-install","cap","sync","android"),plan(self.p,"capacitor","android").commands)
    def test_bubblewrap(self):
        self.npm("@bubblewrap/cli");self.put("twa-manifest.json","{}")
        self.assertEqual(plan(self.p,"bubblewrap","android").commands[-1][-1],"build")
    def test_tauri(self):
        self.npm("@tauri-apps/cli");self.put("src-tauri/Cargo.toml");self.put("src-tauri/Cargo.lock")
        self.assertIn("cargo",plan(self.p,"tauri","linux").tools)
    def test_flutter(self):
        self.put("pubspec.yaml");self.put("pubspec.lock");self.put("android/build.gradle")
        self.assertIn("--enforce-lockfile",plan(self.p,"flutter","android").commands[0])
    def test_react_and_expo(self):
        self.npm("react-native","expo");self.put("android/gradlew")
        for f in ("react-native","expo"): self.assertEqual(plan(self.p,f,"android").target,"android")
    def test_apple_blocked(self):
        with self.assertRaisesRegex(ValueError,"macOS"): plan(self.p,"swift","ios")
    def test_unconfigured_rejected(self):
        with self.assertRaises(ValueError): plan(self.p,"capacitor","android")
    def test_inventory(self):
        self.npm("x");self.assertEqual(npm_inventory(self.p),[{"name":"x","version":"1.0.0","unresolved":False}])
    def test_scanner_missing(self):
        with patch("repo2app.dependency_scan.shutil.which",return_value=None):
            self.assertFalse(scan_osv(self.p)["approved"])
    def test_device_plan(self):
        self.put("x.apk")
        self.assertEqual(adb_plan("emulator-5554",self.p/"x.apk","com.example.app",".Main",True)[1][-1],"com.example.app/.Main")
        with self.assertRaises(ValueError): adb_plan("emulator-5554",self.p/"x.apk","com.example.app",".Main")
        self.assertTrue(interpret_launch(0,"Status: ok\n"))
        self.assertFalse(interpret_launch(1,"Status: ok\n"))
