#!/usr/bin/env python3
"""Tests for Pages-style extensionless static document resolution."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().with_name("static-pages-preview.py")
SPEC = importlib.util.spec_from_file_location("static_pages_preview", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)
resolve_clean_html_path = MODULE.resolve_clean_html_path
PREVIEW = MODULE


class StaticPagesPreviewTests(unittest.TestCase):
    def test_server_accepts_bursty_parallel_page_loads(self):
        self.assertGreaterEqual(PREVIEW.PagesPreviewServer.request_queue_size, 64)
        self.assertTrue(PREVIEW.PagesPreviewServer.daemon_threads)

    def test_root_url_maps_to_index_document(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            index = root / "index.html"
            index.write_text("<h1>Studio</h1>", encoding="utf-8")
            self.assertEqual(resolve_clean_html_path(root, "/"), index)

    def test_index_clean_url_prefers_html_file_over_same_named_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "guides").mkdir()
            (root / "guides.html").write_text("<h1>Guides</h1>", encoding="utf-8")
            self.assertEqual(resolve_clean_html_path(root, "/guides"), root / "guides.html")

    def test_nested_clean_guide_url_maps_to_nested_html_document(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "guides").mkdir()
            document = root / "guides" / "local-business-poster.html"
            document.write_text("<h1>Poster</h1>", encoding="utf-8")
            self.assertEqual(resolve_clean_html_path(root, "/guides/local-business-poster"), document)

    def test_existing_html_and_static_asset_paths_are_unchanged(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "guides").mkdir()
            html = root / "guides" / "local-business-poster.html"
            html.write_text("guide", encoding="utf-8")
            asset = root / "sw.js"
            asset.write_text("worker", encoding="utf-8")
            self.assertEqual(resolve_clean_html_path(root, "/guides/local-business-poster.html"), html)
            self.assertEqual(resolve_clean_html_path(root, "/sw.js"), asset)

    def test_query_string_is_ignored_and_traversal_is_contained(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            privacy = root / "privacy.html"
            privacy.write_text("privacy", encoding="utf-8")
            self.assertEqual(resolve_clean_html_path(root, "/privacy?utm_source=test"), privacy)
            self.assertEqual(resolve_clean_html_path(root, "/../outside.txt"), root / "__invalid_path__")

    def test_event_endpoint_stub_accepts_only_known_events(self):
        import http.client
        import json
        import threading

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "index.html").write_text("<h1>Studio</h1>", encoding="utf-8")
            server = PREVIEW.PagesPreviewServer(("127.0.0.1", 0), lambda *a, **k: PREVIEW.PagesCleanURLHandler(*a, directory=str(root), **k))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                host, port = server.server_address

                def post(body: bytes):
                    connection = http.client.HTTPConnection(host, port, timeout=5)
                    connection.request("POST", "/api/events", body=body, headers={"Content-Type": "application/json"})
                    response = connection.getresponse()
                    status = response.status
                    response.read()
                    connection.close()
                    return status

                self.assertEqual(post(json.dumps({"name": "studio_open", "studio": "quote"}).encode()), 204)
                self.assertEqual(post(json.dumps({"name": "page_view"}).encode()), 400)
                self.assertEqual(post(b"not json"), 400)
            finally:
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
