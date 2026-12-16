import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from repo2app.fdroid_worker import server_build_plan, build_on_fdroid_server

SHA="a"*40
META="b"*40
REPO="https://github.com/a/b"
PKG="com.example.app"
RAW=f"RepoType: git\nRepo: {REPO}.git\nBuilds:\n - commit: {SHA}\n   versionCode: 123\n   sudo: [echo example]\n".encode()
DIGEST=hashlib.sha256(RAW).hexdigest()

class FdroidWorkerTests(unittest.TestCase):
    def test_exact_version_server_only(self):
        p=server_build_plan(RAW,REPO,SHA,PKG,META,DIGEST)
        self.assertEqual(p["argv"],["fdroid","build","--server",PKG+":123"])
        self.assertFalse(p["distribution_approved"])
    def test_wrong_digest_or_commit(self):
        for meta,digest in [("main",DIGEST),(META,"f"*64)]:
            with self.assertRaises(ValueError):
                server_build_plan(RAW,REPO,SHA,PKG,meta,digest)
    def test_authorization(self):
        with self.assertRaises(ValueError):
            build_on_fdroid_server(".",REPO,SHA,PKG,META,DIGEST)
    def test_server_adapter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"metadata").mkdir()
            (root/"metadata"/(PKG+".yml")).write_bytes(RAW)
            def fake_run(argv,**kwargs):
                if argv[0]=="git":
                    return SimpleNamespace(stdout=META+"\n" if argv[3]=="rev-parse" else "")
                self.assertEqual(argv,["fdroid","build","--server",PKG+":123"])
                (root/"unsigned").mkdir()
                (root/"unsigned"/(PKG+"_123.apk")).write_bytes(b"fixture-not-apk")
                return SimpleNamespace(returncode=0)
            with patch("repo2app.fdroid_worker.subprocess.run",side_effect=fake_run):
                r=build_on_fdroid_server(root,REPO,SHA,PKG,META,DIGEST,authorized=True)
                self.assertEqual(r["status"],"built-unsigned-unverified")
                self.assertFalse(r["distribution_approved"])
                with self.assertRaises(ValueError):
                    build_on_fdroid_server(root,REPO,SHA,PKG,META,DIGEST,authorized=True)
