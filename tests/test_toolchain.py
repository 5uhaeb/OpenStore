import tempfile, unittest
from pathlib import Path
from repo2app.toolchain import detect_requirements, select_toolchain, _lookup, AGP_MIN_JDK

def make(root, files):
    for name, text in files.items():
        p = Path(root) / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text)

class T(unittest.TestCase):
    def test_kotlin_dsl_version_catalog(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, {"gradlew": "#!/bin/sh", "settings.gradle.kts": "",
                     "gradle/wrapper/gradle-wrapper.properties": "distributionUrl=https\\://services.gradle.org/distributions/gradle-8.11.1-bin.zip",
                     "gradle/libs.versions.toml": '[versions]\nagp = "8.7.3"\n',
                     "app/build.gradle.kts": "android { compileSdk = 35 }"})
            r = detect_requirements(d)
            self.assertEqual((r["gradle"], r["agp"], r["compile_sdk"], r["dsl"]), ("8.11.1", "8.7.3", 35, "kotlin"))
            self.assertEqual(r["min_jdk"], 17); self.assertEqual(r["max_java"], 23)
            self.assertTrue(r["has_wrapper"])
    def test_groovy_legacy(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, {"gradlew": "x", "settings.gradle": "include ':app'",
                     "gradle/wrapper/gradle-wrapper.properties": "distributionUrl=https\\://x/gradle-7.4.2-all.zip",
                     "build.gradle": "classpath 'com.android.tools.build:gradle:7.2.2'",
                     "app/build.gradle": "android { compileSdkVersion 33 }"})
            r = detect_requirements(d)
            self.assertEqual((r["dsl"], r["agp"], r["compile_sdk"], r["min_jdk"]), ("groovy", "7.2.2", 33, 11))
            self.assertEqual(r["max_java"], 17)
    def test_no_wrapper(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, {"build.gradle": ""})
            self.assertFalse(detect_requirements(d)["has_wrapper"])
    def test_select_picks_compatible_jdk(self):
        req = {"has_wrapper": True, "min_jdk": 17, "max_java": 21, "agp_detected": True, "compile_sdk": 35}
        sdk = {"root": "/s", "build_tools": ["34.0.0"], "licenses_accepted": True, "platforms": [35]}
        r = select_toolchain(req, [{"home": "/j11", "major": 11}, {"home": "/j17", "major": 17}, {"home": "/j25", "major": 25}], sdk)
        self.assertTrue(r["ready"]); self.assertEqual(r["java_major"], 17)
    def test_select_reports_problems(self):
        req = {"has_wrapper": True, "min_jdk": 17, "max_java": 21, "agp_detected": True}
        r = select_toolchain(req, [{"home": "/j11", "major": 11}], {"root": None})
        self.assertFalse(r["ready"]); self.assertEqual(len(r["problems"]), 2)
    def test_unaccepted_licenses_block(self):
        req = {"has_wrapper": True, "min_jdk": 17, "max_java": 21, "agp_detected": True}
        sdk = {"root": "/s", "build_tools": ["34.0.0"], "licenses_accepted": False, "platforms": []}
        r = select_toolchain(req, [{"home": "/j17", "major": 17}], sdk)
        self.assertFalse(r["ready"]); self.assertTrue(any("licenses" in p for p in r["problems"]))

    def test_discover_sdk_unset_is_none(self):
        import os
        from repo2app.toolchain import discover_sdk
        old = {k: os.environ.pop(k, None) for k in ("ANDROID_HOME", "ANDROID_SDK_ROOT")}
        try:
            self.assertIsNone(discover_sdk()["root"])
        finally:
            for k, v in old.items():
                if v: os.environ[k] = v


class CatalogNames(unittest.TestCase):
    def test_androidGradlePlugin_key(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, {"gradlew": "x", "settings.gradle.kts": "",
                     "gradle/wrapper/gradle-wrapper.properties": "distributionUrl=https\\://x/gradle-8.11.1-bin.zip",
                     "gradle/libs.versions.toml": '[versions]\nandroidGradlePlugin = "8.8.0"\nkotlin = "2.1.10"\n'})
            self.assertEqual(detect_requirements(d)["agp"], "8.8.0")
    def test_dashed_key(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, {"gradle/libs.versions.toml": '[versions]\nandroid-gradle-plugin = "7.4.2"\n'})
            self.assertEqual(detect_requirements(d)["agp"], "7.4.2")


class JavaToolchain(unittest.TestCase):
    def test_kotlin_jvmToolchain_raises_min_jdk(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, {"gradlew": "x", "settings.gradle.kts": "",
                     "gradle/wrapper/gradle-wrapper.properties": "distributionUrl=https\\://x/gradle-9.9.1-bin.zip",
                     "gradle/libs.versions.toml": '[versions]\nagp = "9.5.2"\n',
                     "app/build.gradle.kts": "kotlin { jvmToolchain(21) }\nandroid { compileSdk = 37 }"})
            r = detect_requirements(d)
            self.assertEqual((r["java_toolchain"], r["min_jdk"], r["compile_sdk"]), (21, 21, 37))
    def test_select_prefers_required_jdk(self):
        req = {"has_wrapper": True, "min_jdk": 21, "max_java": 25, "agp_detected": True}
        sdk = {"root": "/s", "build_tools": ["34.0.0"], "licenses_accepted": True, "platforms": []}
        r = select_toolchain(req, [{"home": "/j17", "major": 17}, {"home": "/j21", "major": 21}], sdk)
        self.assertEqual(r["java_major"], 21)
