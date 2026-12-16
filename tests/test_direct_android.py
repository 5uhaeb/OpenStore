import tempfile,unittest
from pathlib import Path
from repo2app.direct_android import build_java,_copy_tree
class DirectTests(unittest.TestCase):
    def test_consent(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):build_java(d,d,d,d,d,"https://github.com/acme/app","a"*40,"MIT")
    def test_project_required(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):build_java(d,d,d,d,d,"https://github.com/acme/app","a"*40,"MIT",True)
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);s=p/"src";s.mkdir();(s/"link.java").symlink_to("/etc/passwd")
            with self.assertRaises(ValueError):_copy_tree(s,p/"dest",{".java"})
