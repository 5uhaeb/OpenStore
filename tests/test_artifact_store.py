import tempfile
import unittest
import zipfile
from pathlib import Path
from repo2app.artifact_store import ingest, verify_stored

class ArtifactStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.src = self.root / "file.apk"
        self.store = self.root / "store"

    def make(self, entries):
        with zipfile.ZipFile(self.src, "w") as z:
            for name, data in entries:
                z.writestr(name, data)

    def ingest(self):
        return ingest(self.src, self.store, "apk", "https://github.com/acme/app", "a"*40)

    def test_integrity_and_tampering(self):
        self.make([("AndroidManifest.xml", b"fixture")])
        r = self.ingest()
        self.assertFalse(r["distribution_approved"])
        self.assertTrue(verify_stored(self.store, r["sha256"]))
        (self.store / r["sha256"]).write_bytes(b"tampered")
        self.assertFalse(verify_stored(self.store, r["sha256"]))

    def test_traversal(self):
        self.make([("AndroidManifest.xml", b"fixture"), ("../escape", b"x")])
        with self.assertRaises(ValueError):
            self.ingest()

    def test_missing_manifest(self):
        self.make([("classes.dex", b"fixture")])
        with self.assertRaises(ValueError):
            self.ingest()

    def test_invalid_digest(self):
        with self.assertRaises(ValueError):
            verify_stored(self.store, "../escape")
