import tempfile
import unittest
import zipfile
from pathlib import Path
from repo2app.jobs import JobStore, JobConflict
from repo2app.orchestrator import handoff, resolve_private_artifact

class HandoffTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.p=Path(t.name)
        self.s=JobStore(self.p/"jobs.db")
        self.j=self.s.submit("https://github.com/acme/app","a"*40,"pwa-static")
        self.lease=self.s.claim("worker")
        self.artifact=self.p/"output.zip"
        with zipfile.ZipFile(self.artifact,"w") as z:
            z.writestr("index.html","<html></html>")
            z.writestr("openstore-manifest.webmanifest","{}")
    def test_handoff(self):
        r=handoff(self.s,self.lease,self.artifact,"pwa",self.p/"store")
        self.assertEqual(self.s.get(self.j)["state"],"built")
        self.assertFalse(r["distribution_approved"])
        self.assertTrue(resolve_private_artifact(self.s,self.j,self.p/"store").is_file())
    def test_wrong_kind(self):
        with self.assertRaises(ValueError):
            handoff(self.s,self.lease,self.artifact,"apk",self.p/"store")
    def test_cancelled(self):
        self.s.cancel(self.j)
        with self.assertRaises(JobConflict):
            handoff(self.s,self.lease,self.artifact,"pwa",self.p/"store")
    def test_tampered(self):
        r=handoff(self.s,self.lease,self.artifact,"pwa",self.p/"store")
        (self.p/"store"/r["sha256"]).write_bytes(b"bad")
        with self.assertRaises(ValueError):
            resolve_private_artifact(self.s,self.j,self.p/"store")
