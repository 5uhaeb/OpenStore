import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from repo2app.build_cache import cache_key,read_cached,write_cached
from repo2app.dev_keys import identity
class CacheTests(unittest.TestCase):
    def test_identity_is_project_scoped(self):
        self.assertNotEqual(identity("https://github.com/a/b","x.y"),identity("https://github.com/a/c","x.y"))
        self.assertNotEqual(identity("https://github.com/a/b","x.y"),identity("https://github.com/a/b","x.z"))
    def test_cache_key_changes(self):
        self.assertNotEqual(cache_key({"sha":"a"}),cache_key({"sha":"b"}))
    def test_missing_or_corrupt(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);spec={"repo":"x"};key=cache_key(spec)
            self.assertIsNone(read_cached(p,key,p,"/usr/bin",spec))
            write_cached(p,key,spec,"a"*64)
            self.assertIsNone(read_cached(p,key,p,"/usr/bin",spec))
            self.assertIsNone(read_cached(p,key,p,"/usr/bin",{"repo":"y"}))
    def test_cache_reverifies(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);spec={"repo":"x"};key=cache_key(spec)
            write_cached(p,key,spec,"a"*64)
            with patch("repo2app.build_cache.verify_stored",return_value=True),patch("repo2app.build_cache.inspect_apk",return_value={"structurally_valid":False}):
                self.assertIsNone(read_cached(p,key,p,"/usr/bin",spec))
