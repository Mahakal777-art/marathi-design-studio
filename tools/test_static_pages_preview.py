#!/usr/bin/env python3
"""Tests for Pages-style extensionless static document resolution."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from static_pages_preview import resolve_clean_html_path


class StaticPagesPreviewTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
