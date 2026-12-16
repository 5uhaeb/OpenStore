import tempfile,unittest,json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from repo2app.dependency_scan import scan_osv
from repo2app.apk_static_review import review
from repo2app.apk_inspect import sha256_file

class SecurityTests(unittest.TestCase):
    def test_osv_positive(self):
        data={"results":[{"packages":[{"vulnerabilities":[{"id":"GHSA-fixture"}]}]}]}
        with patch("repo2app.dependency_scan.subprocess.run",return_value=SimpleNamespace(returncode=1,stdout=json.dumps(data))):
            r=scan_osv(".",scanner_path="/test/scanner")
            self.assertTrue(r["findings_present"]);self.assertFalse(r["approved"])
            self.assertEqual(r["vulnerability_ids"],["GHSA-fixture"])
    def test_no_findings_not_approval(self):
        with patch("repo2app.dependency_scan.subprocess.run",return_value=SimpleNamespace(returncode=0,stdout='{"results":[]}')):
            self.assertFalse(scan_osv(".",scanner_path="/test/scanner")["approved"])
    def test_bad_report(self):
        with patch("repo2app.dependency_scan.subprocess.run",return_value=SimpleNamespace(returncode=2,stdout='{"results":[]}')):
            self.assertEqual(scan_osv(".",scanner_path="/test/scanner")["status"],"failed")
    def test_digest_required(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"x.apk";p.write_bytes(b"fixture")
            with self.assertRaises(ValueError):review(p,t,{"sha256":"a"*64,"structurally_valid":True})
