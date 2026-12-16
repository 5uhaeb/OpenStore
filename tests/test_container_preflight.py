import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from repo2app.container_preflight import preflight

class PreflightTests(unittest.TestCase):
    def test_missing_platform_is_blocked(self):
        with tempfile.TemporaryDirectory() as d:
            with patch("repo2app.container_preflight.detect_requirements",return_value={"compile_sdk":35,"has_wrapper":True}),patch("repo2app.container_preflight.discover_jdks",return_value=[{"home":"/jdk","major":17}]),patch("repo2app.container_preflight.discover_sdk",return_value={"root":d,"platforms":[34],"build_tools":["35.0.0"],"licenses_accepted":True}):
                r=preflight(d,d)
                self.assertFalse(r["ready"])
                self.assertIn("SDK platform 35 not installed in builder image",r["problems"])
    def test_installed_platform(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for name in ["platforms/android-35/android.jar","build-tools/35.0.0/aapt2"]:
                f=root/name;f.parent.mkdir(parents=True,exist_ok=True);f.touch()
            with patch("repo2app.container_preflight.detect_requirements",return_value={"compile_sdk":35,"has_wrapper":True}),patch("repo2app.container_preflight.discover_jdks",return_value=[{"home":"/jdk","major":17}]),patch("repo2app.container_preflight.discover_sdk",return_value={"root":d,"platforms":[35],"build_tools":["35.0.0"],"licenses_accepted":True}):
                self.assertTrue(preflight(d,d)["ready"])

    def test_catalog_compile_sdk(self):
        from repo2app.toolchain import detect_requirements
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"app").mkdir()
            (root/"gradle").mkdir()
            (root/"app/build.gradle.kts").write_text("android { compileSdk = libs.versions.compileSdk.get().toInt() }")
            (root/"gradle/libs.versions.toml").write_text('[versions]\ncompileSdk = "35"\n')
            self.assertEqual(detect_requirements(root)["compile_sdk"],35)
