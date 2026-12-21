#!/usr/bin/env python3
"""Unit tests for scripts/readme_sync_transform.py."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from readme_sync_transform import main, transform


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

    def test_strips_md_extension_from_docs_links_preserving_anchor_and_query(self) -> None:
        raw = (
            "# T\n\n"
            "[a](https://docs.snyk.io/developer-tools/snyk-cli/overview.md) "
            "[b](https://docs.snyk.io/navigate-the-snyk-web-ui.md#where-things-moved) "
            "[c](https://docs.snyk.io/x/y.md?a=1#frag) "
            "[d](https://example.com/file.md) "
            "[e](https://docs.snyk.io/x/y)\n"
        )
        out = transform(raw)
        self.assertIn("(https://docs.snyk.io/developer-tools/snyk-cli/overview)", out)
        self.assertIn("(https://docs.snyk.io/navigate-the-snyk-web-ui#where-things-moved)", out)
        self.assertIn("(https://docs.snyk.io/x/y?a=1#frag)", out)
        self.assertIn("(https://example.com/file.md)", out)
        self.assertIn("(https://docs.snyk.io/x/y)", out)

    def test_allows_missing_frontmatter_and_index(self) -> None:
        raw = "# Visual Studio extension\n\nBody.\n"
        self.assertEqual(transform(raw), raw)

    def test_strips_utf8_bom(self) -> None:
        raw = "\ufeff# Visual Studio extension\n\nBody.\n"
        self.assertEqual(transform(raw), "# Visual Studio extension\n\nBody.\n")

    def test_thematic_break_without_yaml_is_preserved_after_heading(self) -> None:
        raw = "# Visual Studio extension\n\n---\n\nBody.\n"
        self.assertEqual(transform(raw), raw)

    def test_incomplete_yaml_frontmatter_fails_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "incomplete"):
            transform("---\ntitle: broken\n# Heading\n")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            transform("---\n\ntitle: broken\n# Heading\n")

    def test_empty_after_strip_fails_closed(self) -> None:
        raw = "---\ntitle: only\n---\n\n> ## Documentation Index\n> only index\n\n"
        with self.assertRaisesRegex(ValueError, "empty"):
            transform(raw)

    def test_html_payload_fails_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "HTML"):
            transform("<!DOCTYPE html><html><body>nope</body></html>\n")

    def test_missing_heading_fails_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "heading"):
            transform("Just a paragraph with no heading.\n")

    def test_non_leading_heading_fails_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "heading"):
            transform("Preface.\n\n# Visual Studio extension\n")

    def test_gitbook_markers_fail_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "GitBook"):
            transform(
                "# Visual Studio extension\n\n{% hint style=\"info\" %}\nnote\n{% endhint %}\n"
            )
        with self.assertRaisesRegex(ValueError, "GitBook"):
            transform("# Visual Studio extension\n\n{% tabs %}\nTab\n{% endtabs %}\n")
        with self.assertRaisesRegex(ValueError, "GitBook"):
            transform("# Visual Studio extension\n\n# Agent Instructions\n\nMore.\n")

    def test_mdx_components_fail_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "MDX"):
            transform("# Visual Studio extension\n\n<Note>Heads up</Note>\n")
        with self.assertRaisesRegex(ValueError, "MDX"):
            transform("# Visual Studio extension\n\n<Frame>\n![x](https://docs.snyk.io/x.png)\n</Frame>\n")

    def test_dotnet_generic_type_names_are_allowed(self) -> None:
        raw = (
            "# Visual Studio extension\n\n"
            "Supports `Task<TResult>` and `List<String>` in examples.\n"
        )
        self.assertEqual(transform(raw), raw)

    def test_root_relative_links_fail_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "root-relative"):
            transform("# Visual Studio extension\n\nSee [docs](/developer-tools).\n")
        with self.assertRaisesRegex(ValueError, "root-relative"):
            transform('# Visual Studio extension\n\n<img src="/images/x.png" />\n')

    def test_documentation_index_stops_before_following_blockquote(self) -> None:
        raw = (
            "> ## Documentation Index\n"
            "> first\n"
            "\n"
            "# Visual Studio extension\n"
            "\n"
            "> **Note**\n"
            "> keep me\n"
        )
        out = transform(raw)
        self.assertTrue(out.startswith("# Visual Studio extension\n"))
        self.assertIn("> **Note**", out)
        self.assertNotIn("Documentation Index", out)

    def test_non_leading_documentation_index_is_preserved(self) -> None:
        raw = (
            "# Visual Studio extension\n"
            "\n"
            "> ## Documentation Index\n"
            "> should stay because it is not leading\n"
        )
        self.assertEqual(transform(raw), raw)

    def test_main_writes_on_success_and_exits_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "in.md"
            destination = root / "out" / "README.md"
            source.write_text("# Visual Studio extension\n\nBody.\n", encoding="utf-8")
            self.assertEqual(main([str(source), str(destination)]), 0)
            self.assertEqual(
                destination.read_text(encoding="utf-8"),
                "# Visual Studio extension\n\nBody.\n",
            )

    def test_main_exits_one_without_writing_on_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "in.md"
            destination = root / "README.md"
            source.write_text("<!DOCTYPE html><html></html>\n", encoding="utf-8")
            self.assertEqual(main([str(source), str(destination)]), 1)
            self.assertFalse(destination.exists())

    def test_main_leaves_existing_output_unchanged_on_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "in.md"
            destination = root / "README.md"
            destination.write_text("# keep me\n", encoding="utf-8")
            source.write_text("<!DOCTYPE html><html></html>\n", encoding="utf-8")
            self.assertEqual(main([str(source), str(destination)]), 1)
            self.assertEqual(destination.read_text(encoding="utf-8"), "# keep me\n")


if __name__ == "__main__":
    unittest.main()
