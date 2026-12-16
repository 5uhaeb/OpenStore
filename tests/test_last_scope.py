import tempfile
import unittest
from pathlib import Path
from repo2app.apple import apple_plan
from repo2app.convert import convert_static
from repo2app.jobs import JobStore

class LastScopeTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.p=Path(t.name)
    def test_apple_simulator_plan(self):
        (self.p/"Demo.xcodeproj").mkdir()
        p=apple_plan(self.p,"Demo.xcodeproj","Demo","ios-simulator","darwin")
        self.assertIn("iphonesimulator",p.commands[0])
        self.assertIn("CODE_SIGNING_ALLOWED=NO",p.commands[0])
    def test_apple_macos_plan(self):
        (self.p/"Demo.xcodeproj").mkdir()
        self.assertIn("macosx",apple_plan(self.p,"Demo.xcodeproj","Demo","macos","darwin").commands[0])
    def test_apple_host_gate(self):
        with self.assertRaises(ValueError): apple_plan(self.p,"Demo.xcodeproj","Demo","macos","linux")
    def test_apple_escape(self):
        with self.assertRaises(ValueError): apple_plan(self.p,"../Demo.xcodeproj","Demo","macos","darwin")
    def test_conversion_requires_consent(self):
        with self.assertRaises(ValueError): convert_static("https://github.com/acme/app","a"*40,"MIT","Demo",self.p)
    def test_specific_claim(self):
        s=JobStore(self.p/"jobs.db")
        a=s.submit("https://github.com/acme/app","a"*40,"pwa-static")
        b=s.submit("https://github.com/acme/app","b"*40,"pwa-static")
        self.assertEqual(s.claim_specific(b,"worker")["id"],b)
        self.assertEqual(s.get(a)["state"],"queued")
