import unittest
from repo2app.fdroid_recipe import plan_recipe
class RecipeTests(unittest.TestCase):
    def test_exact_match(self):
        sha="a"*40
        raw=("RepoType: git\nRepo: https://github.com/a/b.git\nBuilds:\n - commit: "+sha+"\n   versionCode: 1\n   sudo: [echo example]\n").encode()
        p=plan_recipe(raw,"https://github.com/a/b",sha,"com.example.app")
        self.assertEqual(p["status"],"planned-not-built")
        self.assertTrue(p["requires_review"])
        self.assertIsNone(plan_recipe(raw,"https://github.com/a/c",sha,"com.example.app"))
        self.assertIsNone(plan_recipe(raw,"https://github.com/a/b","b"*40,"com.example.app"))
        self.assertIsNone(plan_recipe(raw+b"   disable: broken\n","https://github.com/a/b",sha,"com.example.app"))
