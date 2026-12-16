import tempfile,unittest
from pathlib import Path
from repo2app.release_sign import sign_candidate,_private_file
class ReleaseTests(unittest.TestCase):
    def test_requires_authorization(self):
        with self.assertRaises(ValueError):sign_candidate("a","b","c","d","alias","e","f","a"*64,"b"*64)
    def test_rejects_public_key_file(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"key";p.write_bytes(b"fixture");p.chmod(0o644)
            with self.assertRaises(ValueError):_private_file(p)
    def test_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"key";p.write_bytes(b"fixture");p.chmod(0o600)
            q=Path(t)/"link";q.symlink_to(p)
            with self.assertRaises(ValueError):_private_file(q)
