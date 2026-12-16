import unittest
from unittest.mock import patch
import app


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = app.app.test_client()

    def test_health(self):
        r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json["status"], "ok")

    def test_invalid_url(self):
        r = self.client.post("/api/inspect", json={"url":"http://localhost:8080"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("error", r.json)

    def test_bad_search(self):
        r = self.client.get("/api/search?q=x")
        self.assertEqual(r.status_code, 400)

    def test_no_build_endpoint(self):
        self.assertEqual(self.client.post("/api/build").status_code, 404)

    def test_headers(self):
        r = self.client.get("/")
        self.assertIn("default-src", r.headers["Content-Security-Policy"])
        self.assertEqual(r.status_code, 200)


if __name__ == "__main__":
    unittest.main()
