import tempfile
import unittest
import zipfile
from pathlib import Path
from repo2app.jobs import JobStore
from repo2app.orchestrator import handoff
from repo2app.approval import REQUIRED
from repo2app.private_download import export_approved

class DownloadTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.p=Path(t.name)
        self.s=JobStore(self.p/"jobs.db")
        self.j=self.s.submit("https://github.com/acme/app","a"*40,"pwa-static")
        lease=self.s.claim("worker")
        a=self.p/"source.zip"
        with zipfile.ZipFile(a,"w") as z:
            z.writestr("index.html","<html></html>")
            z.writestr("openstore-manifest.webmanifest","{}")
        self.r=handoff(self.s,lease,a,"pwa",self.p/"store")
        self.e={k:{"sha256":self.r["sha256"],"passed":True,"reference":"test-fixture"} for k in REQUIRED}
    def export(self,e):
        return export_approved(self.s,self.j,self.p/"store",self.p/"export.zip",e)
    def test_denied_without_evidence(self):
        with self.assertRaises(PermissionError):self.export({})
        self.assertFalse((self.p/"export.zip").exists())
    def test_export_and_no_overwrite(self):
        r=self.export(self.e)
        self.assertEqual(r["sha256"],self.r["sha256"])
        with self.assertRaises(FileExistsError):self.export(self.e)
    def test_tampered(self):
        (self.p/"store"/self.r["sha256"]).write_bytes(b"changed")
        with self.assertRaises(ValueError):self.export(self.e)
