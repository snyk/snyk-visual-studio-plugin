#!/usr/bin/env python3
"""Unit tests for scripts/readme_sync_transform.py."""

from __future__ import annotations

import unittest

from readme_sync_transform import transform


class ReadmeSyncTransformTests(unittest.TestCase):
    def test_strips_frontmatter_and_documentation_index(self) -> None:
        raw = (
            "---\n"
            'title: "Visual Studio extension"\n'
            "description: example\n"
            "---\n"
            "\n"
            "> ## Documentation Index\n"
            "> Fetch the complete documentation index at https://docs.snyk.io/llms.txt.\n"
            ">\n"
            "> Use this file to discover all available pages.\n"
            "\n"
            "# Visual Studio extension\n"
            "\n"
            "Hello [docs](https://docs.snyk.io/developer-tools).\n"
        )
        out = transform(raw)
        self.assertTrue(out.startswith("# Visual Studio extension\n"))
        self.assertNotIn("Documentation Index", out)
        self.assertNotIn("title:", out)
        self.assertIn("https://docs.snyk.io/developer-tools", out)

    def test_allows_missing_frontmatter_and_index(self) -> None:
        raw = "# Visual Studio extension\n\nBody.\n"
        self.assertEqual(transform(raw), raw)

    def test_incomplete_frontmatter_fails_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "incomplete"):
            transform("---\ntitle: broken\n# Heading\n")

    def test_empty_after_strip_fails_closed(self) -> None:
        raw = "---\ntitle: only\n---\n\n> ## Documentation Index\n> only index\n\n"
        with self.assertRaisesRegex(ValueError, "empty"):
            transform(raw)

    def test_html_payload_fails_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "HTML"):
            transform("<!DOCTYPE html><html><body>nope</body></html>\n")

    def test_gitbook_markers_fail_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "GitBook"):
            transform("# Visual Studio extension\n\n{% hint style=\"info\" %}\nnote\n{% endhint %}\n")
        with self.assertRaisesRegex(ValueError, "GitBook"):
            transform("# Visual Studio extension\n\n# Agent Instructions\n\nMore.\n")

    def test_documentation_index_tolerates_blank_lines_in_blockquote(self) -> None:
        raw = (
            "> ## Documentation Index\n"
            "> first\n"
            "\n"
            "> second\n"
            "\n"
            "# Visual Studio extension\n"
        )
        out = transform(raw)
        self.assertEqual(out, "# Visual Studio extension\n")


if __name__ == "__main__":
    unittest.main()
