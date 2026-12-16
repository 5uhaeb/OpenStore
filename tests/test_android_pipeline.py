import unittest,tempfile,zipfile
from pathlib import Path
from unittest.mock import patch
from repo2app.android_pipeline import build_android
from repo2app.apk_inspect import sha256_file
RECORD={"repository":"acme/app","commit":"a"*40,"license":"MIT","redistribution_precheck":True,"android":{"kind":"gradle-android","gradle_wrapper":True,"modules":["app"]}}
def builder(record,dest,image,module,consent):
    with zipfile.ZipFile(Path(dest)/"app.apk","w") as z:z.writestr("AndroidManifest.xml","fixture")
    return {"status":"built-unverified","exit_code":0,"apk_files":["app.apk"]}
def inspector(apk,tools):
    return {"structurally_valid":True,"launchable_activity":"acme.Main","sha256":sha256_file(apk),"signature":{"debug_cert":True}}
class AndroidTests(unittest.TestCase):
    def test_handoff(self):
        with tempfile.TemporaryDirectory() as d,patch("repo2app.android_pipeline.inspect_apk",side_effect=inspector):
            result=build_android(RECORD,d,d,"fixture",authorized=True,builder=builder)
            self.assertFalse(result["artifact"]["distribution_approved"])
            self.assertTrue(result["artifact"]["inspection"]["signature"]["debug_cert"])
    def test_consent(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):build_android(RECORD,d,d,"fixture",builder=builder)
    def test_inspection_fails_closed(self):
        with tempfile.TemporaryDirectory() as d,patch("repo2app.android_pipeline.inspect_apk",return_value={"structurally_valid":False}):
            with self.assertRaises(ValueError):build_android(RECORD,d,d,"fixture",authorized=True,builder=builder)
