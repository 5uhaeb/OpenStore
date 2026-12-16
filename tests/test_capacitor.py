import unittest
from repo2app.capacitor import plan_wrap, community_app_id
from repo2app.core import RepoError
from repo2app.web_analyze import analyze_package

class T(unittest.TestCase):
    def test_vite_react_static(self):
        a = analyze_package({"dependencies": {"react": "18"}, "devDependencies": {"vite": "5"},
                             "scripts": {"build": "vite build"}}, {"package-lock.json"})
        self.assertEqual((a["framework"], a["classification"], a["output_dir_guess"], a["lockfile"]),
                         ("react+vite", "static-frontend", "dist", "package-lock.json"))
    def test_cra_build_dir(self):
        a = analyze_package({"dependencies": {"react": "18", "react-scripts": "5"}, "scripts": {"build": "x"}})
        self.assertEqual((a["framework"], a["output_dir_guess"]), ("react-cra", "build"))
    def test_express_server_rejected(self):
        a = analyze_package({"dependencies": {"express": "4", "react": "18"}, "scripts": {"build": "x", "start": "node server.js"}})
        self.assertEqual(a["classification"], "server-dependent")
        with self.assertRaises(RepoError) as cm:
            plan_wrap("o", "r", "a" * 40, {"dependencies": {"express": "4"}, "scripts": {"build": "x"}})
        self.assertIn("express", str(cm.exception))
    def test_next_is_not_blindly_wrapped(self):
        with self.assertRaises(RepoError):
            plan_wrap("o", "r", "a" * 40, {"dependencies": {"next": "14", "react": "18"}, "scripts": {"build": "next build"}})
    def test_plain_static_site(self):
        p = plan_wrap("mdn", "pwa-examples", "b" * 40, {}, {"index.html"})
        self.assertEqual(p["web_dir"], "."); self.assertNotIn(["npm", "run", "build"], p["steps"])
    def test_nothing_to_wrap(self):
        with self.assertRaises(RepoError):
            plan_wrap("o", "r", "a" * 40, {"name": "x"}, set())
    def test_app_id_is_community_namespaced_and_valid(self):
        self.assertEqual(community_app_id("Ionic-Team", "ionic-conference-app"), "community.openstore.ionicteam.ionicconferenceapp")
        self.assertEqual(community_app_id("5uhaeb", "2048"), "community.openstore.a5uhaeb.a2048")
    def test_existing_capacitor_uses_own_config(self):
        p = plan_wrap("o", "r", "a" * 40, {"dependencies": {"@capacitor/core": "6"}, "scripts": {"build": "x"}}, {"android/gradlew", "package.json"})
        self.assertEqual(p["route"], "capacitor-existing"); self.assertNotIn("app_id", p)
    def test_steps_are_argv_lists(self):
        p = plan_wrap("o", "r", "a" * 40, {"scripts": {"build": "x"}, "dependencies": {"vue": "3"}})
        self.assertTrue(all(isinstance(s, list) and all(isinstance(x, str) for x in s) for s in p["steps"]))
