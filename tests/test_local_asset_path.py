import shutil
import subprocess
import tempfile
from pathlib import Path
import pytest
from repo2app.web_android import LOCAL_ASSET_PATH

@pytest.mark.skipif(not shutil.which("javac") or not shutil.which("java"), reason="JDK required")
def test_local_asset_path_java():
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        (root/"LocalAssetPath.java").write_text(LOCAL_ASSET_PATH.replace("package APP_PACKAGE;", ""))
        (root/"Check.java").write_text(r"""public class Check {
          static void eq(String path,String encoded,String want) {
            String got=LocalAssetPath.resolve(path,encoded);
            if(!java.util.Objects.equals(got,want)) throw new AssertionError(path+" -> "+got);
          }
          public static void main(String[] args) {
            eq("/","/","index.html");
            eq("/part1/","/part1/","part1/index.html");
            eq("/part1","/part1","part1");
            eq("/assets/app.js","/assets/app.js","assets/app.js");
            eq("/www/app.js","/www/app.js","www/app.js");
            eq("/a b.js","/a%20b.js","a b.js");
            eq("/../private","/%2e%2e/private",null);
            eq("/a/../private","/a/../private",null);
            eq("/a//b","/a//b",null);
            eq("/a/b","/a%2fb",null);
            eq("/a%2fb","/a%252fb",null);
            eq("/a\\b","/a%5Cb",null);
            eq("relative","relative",null);
            eq(null,null,null);
          }
        }""")
        subprocess.run(["javac","LocalAssetPath.java","Check.java"],cwd=root,check=True,timeout=30)
        subprocess.run(["java","-cp",str(root),"Check"],cwd=root,check=True,timeout=30)
