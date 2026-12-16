import unittest
from repo2app.platforms import route_for_paths


class FrameworkRoutingTests(unittest.TestCase):
    def test_plain_web_offers_conversion_not_build(self):
        x = route_for_paths({"package.json", "index.html", "src/App.tsx"})
        self.assertEqual([r["readiness"] for r in x],
                         ["conversion-needed", "conversion-needed"])
        self.assertEqual(x[0]["framework"], "Capacitor migration")

    def test_tauri_recognized(self):
        x = route_for_paths({"package.json", "src-tauri/tauri.conf.json",
                             "index.html", "src/main.ts"})
        self.assertEqual(len(x), 1)
        self.assertEqual(x[0]["framework"], "Tauri")
        self.assertIn("ios", x[0]["targets"])

    def test_capacitor_recognized(self):
        x = route_for_paths({"package.json", "capacitor.config.ts", "index.html"})
        self.assertEqual(x[0]["framework"], "Capacitor")
        self.assertNotIn("conversion-needed", [r["readiness"] for r in x])

    def test_gradle_android(self):
        x = route_for_paths({"settings.gradle.kts", "gradlew",
                             "app/src/main/AndroidManifest.xml"})
        self.assertEqual(x[0]["framework"], "Android Gradle")

    def test_unknown_source_is_not_auto_wrapped(self):
        x = route_for_paths({"server/main.py", "requirements.txt", "README.md"})
        self.assertEqual(x[0]["readiness"], "unsupported")

    def test_flutter_not_mislabeled_web(self):
        x = route_for_paths({"pubspec.yaml", "lib/main.dart", "web/index.html"})
        self.assertEqual(x[0]["framework"], "Flutter")

    def test_expo_requires_additional_signal(self):
        x = route_for_paths({"package.json", "app.json", "expo-env.d.ts"})
        self.assertEqual(x[0]["framework"], "Expo")


if __name__ == "__main__":
    unittest.main()
