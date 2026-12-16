import unittest
from unittest.mock import Mock
from repo2app.core import RepoError, parse_repo_url, detect_android, build_plan, inspect


class FakeSession:
    def __init__(self, data):
        self.data = data
        self.urls = []
    def get(self, url, **kwargs):
        self.urls.append(url)
        key = url.split("https://api.github.com")[1]
        result = Mock()
        result.status_code = 200
        result.json.return_value = self.data[key]
        return result


class CoreTests(unittest.TestCase):
    def test_url_validation(self):
        self.assertEqual(parse_repo_url("https://github.com/owner/repo.git"), ("owner", "repo"))
        for bad in ["http://github.com/a/b", "https://evil.com/a/b",
                    "https://github.com/a/b/tree/main", "https://github.com/a/b?token=x",
                    "https://user:pass@github.com/a/b", "https://github.com/a/../../b",
                    "https://github.com/a/b#oops", "file:///etc/passwd"]:
            with self.subTest(bad=bad), self.assertRaises(RepoError):
                parse_repo_url(bad)
    def test_android_detector(self):
        found = detect_android({"settings.gradle.kts", "gradlew", "app/build.gradle.kts",
                                "app/src/main/AndroidManifest.xml", "README.md"})
        self.assertEqual(found["kind"], "gradle-android")
        self.assertEqual(found["modules"], ["app"])
        self.assertEqual(detect_android({"README.md","package.json"})["kind"], "unsupported")
    def test_plan_restrictions(self):
        data = {"redistribution_precheck":True,"repository":"x/y","commit":"a"*40,
                "license":"MIT","android":{"kind":"gradle-android","modules":["app"],"gradle_wrapper":True}}
        self.assertEqual(build_plan(data)["gradle_task"], ":app:assembleDebug")
        with self.assertRaises(RepoError):
            build_plan(data, "not_found")
        data["redistribution_precheck"] = False
        with self.assertRaises(RepoError):
            build_plan(data)
    def test_inspect_fixture(self):
        data = {
            "/repos/acme/editor":{"full_name":"acme/editor","default_branch":"main",
                "owner":{"login":"acme"},"license":{"spdx_id":"MIT"},"description":"Video editor","stargazers_count":42},
            "/repos/acme/editor/commits/main":{"sha":"b"*40},
            "/repos/acme/editor/git/trees/"+"b"*40+"?recursive=1":{"tree":[
                {"path":f,"type":"blob"} for f in
                ("gradlew","settings.gradle","app/build.gradle","app/src/main/AndroidManifest.xml")]},
            "/repos/acme/editor/releases?per_page=10":[{"tag_name":"v1","assets":[
                {"name":"editor.apk","size":12345,"browser_download_url":"https://github.com/acme/editor/releases/download/v1/editor.apk"}]}],
        }
        out = inspect("https://github.com/acme/editor", FakeSession(data))
        self.assertTrue(out["build_available"])
        self.assertEqual(out["releases"][0]["source"],"upstream-unverified")
        self.assertEqual(out["owner"],"acme")


if __name__ == "__main__":
    unittest.main()
