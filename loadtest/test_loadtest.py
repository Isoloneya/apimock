import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from loadtest import percentile, report, run


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(500 if self.path == "/fail" else 200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args):
        pass


class LoadTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_counts_success(self):
        stats = run(self.url, 20, 4, 5)
        self.assertEqual((stats["failed"], stats["statuses"][200]), (0, 20))

    def test_counts_server_errors(self):
        stats = run(self.url + "/fail", 5, 2, 5)
        self.assertEqual((stats["failed"], stats["statuses"][500]), (5, 5))
        self.assertIn("100.0%", report(stats))

    def test_counts_connection_errors(self):
        stats = run("http://127.0.0.1:1", 3, 1, 1)
        self.assertEqual(stats["statuses"]["error"], 3)

    def test_percentile(self):
        values = list(range(1, 101))
        self.assertEqual((percentile(values, 50), percentile(values, 95)), (50, 95))
        self.assertEqual(percentile([7], 99), 7)


if __name__ == "__main__":
    unittest.main()