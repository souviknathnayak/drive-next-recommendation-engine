import json
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

from app.server import Handler


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def request(self, method, path, body=None):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        self.addCleanup(connection.close)
        connection.request(method, path, body)
        response = connection.getresponse()
        return response.status, response.read()

    def test_home_page_loads(self):
        status, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"DriveNext", body)

    def test_recommend_uses_demo_catalog_by_default(self):
        status, body = self.request("POST", "/api/recommend", '{"profile": {"preferences": ["trail"]}}')
        self.assertEqual(status, 200)
        self.assertEqual(len(json.loads(body)["recommendations"]), 3)

    def test_bad_input_returns_400(self):
        for body in ("not json", "[]", '{"catalog": [{}]}', '{"profile": []}'):
            with self.subTest(body=body):
                self.assertEqual(self.request("POST", "/api/recommend", body)[0], 400)

    def test_unknown_path_returns_404(self):
        self.assertEqual(self.request("GET", "/nope")[0], 404)


if __name__ == "__main__":
    unittest.main()
