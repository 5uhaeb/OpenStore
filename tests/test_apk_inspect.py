import tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from repo2app.apk_inspect import parse_badging,parse_apksigner,sha256_file,inspect_apk
BADGING="package: name='com.example.app' versionCode='1' versionName='1.0'\nsdkVersion:'21'\ntargetSdkVersion:'35'\nuses-permission: name='android.permission.INTERNET'\nlaunchable-activity: name='com.example.app.Main'\n"
SIG="Java warning\nVerifies\nVerified using v2 scheme (APK Signature Scheme v2): true\nSigner #1 certificate DN: C=US, CN=Android Debug\nSigner #1 certificate SHA-256 digest: "+"a"*64+"\n"
class APKTests(unittest.TestCase):
    def test_badging(self):
        d=parse_badging(BADGING)
        self.assertEqual(d["package"],"com.example.app")
        self.assertEqual(d["permissions"],["android.permission.INTERNET"])
    def test_signature_with_jvm_warning(self):
        d=parse_apksigner(SIG)
        self.assertTrue(d["verifies"]);self.assertTrue(d["debug_cert"])
        self.assertEqual(d["certificate_sha256"],["a"*64])
    def test_unsigned(self):
        self.assertFalse(parse_apksigner("DOES NOT VERIFY")["verifies"])
    def test_sha(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a";p.write_bytes(b"abc")
            self.assertEqual(sha256_file(p),"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
    def test_nonzero_fails_even_with_success_text(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.apk"
            with zipfile.ZipFile(p,"w") as z:z.writestr("AndroidManifest.xml","fixture")
            with patch("repo2app.apk_inspect.subprocess.run",return_value=SimpleNamespace(returncode=1,stdout=BADGING,stderr="")):
                with self.assertRaises(ValueError):inspect_apk(p,d)
    def test_inspection_fixture(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.apk"
            with zipfile.ZipFile(p,"w") as z:z.writestr("AndroidManifest.xml","fixture")
            with patch("repo2app.apk_inspect._run",side_effect=[BADGING,SIG]):
                r=inspect_apk(p,d)
            self.assertTrue(r["structurally_valid"]);self.assertIn("install",r["not_verified"])


class ModernBadgingTests(unittest.TestCase):
    def test_api35_badging(self):
        from repo2app.apk_inspect import parse_badging
        r=parse_badging("minSdkVersion:'23'\ntargetSdkVersion:'35'\napplication: label='OpenStore Smoke' icon=''\n")
        self.assertEqual(r['min_sdk'],'23')
        self.assertEqual(r['target_sdk'],'35')
        self.assertEqual(r['label'],'OpenStore Smoke')
