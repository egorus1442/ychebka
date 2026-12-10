import sqlite3
import tempfile
import unittest
from pathlib import Path

from robot import fetch_document, normalize_url, open_database, process_initial_queue


class FakeResponse:
    def __init__(self, html="", status=200, headers=None):
        self.status_code = status
        self.content = html.encode("utf-8")
        self.text = html
        self.headers = headers or {}
        self.encoding = "utf-8"


class FakeClient:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.headers_seen = []

    def get(self, _url, headers=None):
        self.headers_seen.append(headers or {})
        response = next(self.responses)
        if isinstance(response, BaseException):
            raise response
        return response


class RobotTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = open_database(Path(self.temp.name) / "crawler.db")

    def tearDown(self):
        self.db.close()
        self.temp.cleanup()

    def test_url_normalization(self):
        value = normalize_url("HTTPS://Example.COM:443/рыба?b=2&a=1#part")
        self.assertEqual(value, "https://example.com/%D1%80%D1%8B%D0%B1%D0%B0?a=1&b=2")

    def test_unchanged_html_is_not_rewritten(self):
        url = "https://example.com/fish"
        first = FakeResponse("<html>рыба</html>", headers={"ETag": '"v1"'})
        self.assertEqual(fetch_document(self.db, FakeClient([first]), url, "test"), "сохранён")
        self.db.execute("UPDATE documents SET crawled_at = 123 WHERE url = ?", (url,))
        self.db.commit()

        client = FakeClient([FakeResponse("<html>рыба</html>")])
        self.assertIn("не изменён", fetch_document(self.db, client, url, "test"))
        row = self.db.execute("SELECT * FROM documents WHERE url = ?", (url,)).fetchone()
        self.assertEqual(row["crawled_at"], 123)
        self.assertEqual(client.headers_seen[0]["If-None-Match"], '"v1"')

    def test_interrupted_url_returns_to_queue(self):
        url = "https://example.com/fish"
        self.db.execute("INSERT INTO frontier(url, source) VALUES (?, ?)", (url, "test"))
        self.db.commit()
        with self.assertRaises(KeyboardInterrupt):
            process_initial_queue(self.db, FakeClient([KeyboardInterrupt()]))
        status = self.db.execute("SELECT status FROM frontier WHERE url = ?", (url,)).fetchone()[0]
        self.assertEqual(status, "pending")


if __name__ == "__main__":
    unittest.main()
