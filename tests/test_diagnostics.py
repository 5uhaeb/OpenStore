import tempfile
import unittest
from pathlib import Path
from repo2app.diagnostics import diagnose_log

class DiagnosticsTests(unittest.TestCase):
    def test_missing_sdk(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"build.log"
            p.write_text("Android SDK not found\nBUILD FAILED\n")
            result=diagnose_log(p)
            self.assertEqual(result["status"],"BUILD FAILED")
            self.assertTrue(any("SDK" in c["label"] for c in result["causes"]))
            self.assertTrue(result["advisory_only"])
    def test_missing_log(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                diagnose_log(Path(d)/"missing")
