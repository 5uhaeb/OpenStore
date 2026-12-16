import tempfile
import unittest
import pathlib
import zipfile
from repo2app.static_web import package_static
from repo2app.core import RepoError

class StaticTests(unittest.TestCase):
    def test_reproducible_package(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d); src=p/"src";src.mkdir()
            (src/"index.html").write_text("<html><head></head><body>Hello</body></html>")
            (src/"app.js").write_text("console.log('hello')")
            args=(src,p/"a.zip","Test","https://github.com/acme/test","a"*40,"MIT")
            a=package_static(*args)
            b=package_static(src,p/"b.zip",*args[2:])
            self.assertEqual(a["sha256"],b["sha256"])
            with zipfile.ZipFile(p/"a.zip") as z:
                self.assertIn("openstore-sw.js",z.namelist())
                self.assertIn(b"openstore-manifest",z.read("index.html"))
    def test_reject_unknown_license(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);(p/"index.html").write_text("<head></head>")
            with self.assertRaises(RepoError):
                package_static(p,p.parent/"a.zip","Test","https://github.com/acme/test","a"*40,"NOASSERTION")
    def test_reject_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);src=p/"src";src.mkdir()
            (src/"index.html").write_text("<head></head>")
            (src/"link").symlink_to("/etc/passwd")
            with self.assertRaises(RepoError):
                package_static(src,p/"a.zip","Test","https://github.com/acme/test","a"*40,"MIT")
