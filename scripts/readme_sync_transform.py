#!/usr/bin/env python3
"""Prepare docs.snyk.io Mintlify .md export for the extension README sync."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

FRONTMATTER_RE = re.compile(r"^---\r?\n.*?\r?\n---\r?\n", re.DOTALL)
DOC_INDEX_HEADING_RE = re.compile(r"^>\s*##\s+Documentation Index\s*$")
GITBOOK_MARKER_RE = re.compile(
    r"(?m)^(?:\{%\s*(?:hint|endhint)\b|# Agent Instructions\s*$)"
)


def strip_frontmatter(text: str) -> str:
    if not text.startswith("---"):
        return text
    match = FRONTMATTER_RE.match(text)
    if match is None:
        raise ValueError("content starts with --- but YAML frontmatter is incomplete")
    return text[match.end() :]


def _blockquote_continues(lines: list[str], index: int) -> bool:
    if index >= len(lines):
        return False
    if lines[index].startswith(">"):
        return True
    if lines[index].strip() != "":
        return False
    look_ahead = index + 1
    while look_ahead < len(lines) and lines[look_ahead].strip() == "":
        look_ahead += 1
    return look_ahead < len(lines) and lines[look_ahead].startswith(">")


def strip_documentation_index(text: str) -> str:
    lines = text.splitlines(keepends=True)
    index = 0
    while index < len(lines) and lines[index].strip() == "":
        index += 1
    if index >= len(lines) or not DOC_INDEX_HEADING_RE.match(lines[index]):
        return "".join(lines)

    index += 1
    while _blockquote_continues(lines, index):
        index += 1
    while index < len(lines) and lines[index].strip() == "":
        index += 1
    return "".join(lines[index:])


def looks_like_html(text: str) -> bool:
    stripped = text.lstrip().lower()
    return stripped.startswith("<!doctype html") or stripped.startswith("<html")


def transform(text: str) -> str:
    text = strip_frontmatter(text)
    text = strip_documentation_index(text)
    if not text.strip():
        raise ValueError("transformed markdown is empty")
    if looks_like_html(text):
        raise ValueError("transformed content looks like HTML, not markdown")
    if GITBOOK_MARKER_RE.search(text):
        raise ValueError("source still looks like GitBook markdown; aborting until Mintlify cutover")
    if not text.endswith("\n"):
        text += "\n"
    return text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_path", type=Path)
    parser.add_argument("output_path", type=Path)
    args = parser.parse_args(argv)

    raw = args.input_path.read_text(encoding="utf-8")
    try:
        transformed = transform(raw)
    except ValueError as exc:
        print(f"readme_sync_transform: {exc}", file=sys.stderr)
        return 1

    args.output_path.write_text(transformed, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
