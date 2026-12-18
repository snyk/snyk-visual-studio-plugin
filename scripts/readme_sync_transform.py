#!/usr/bin/env python3
"""Prepare docs.snyk.io Mintlify .md export for the extension README sync."""

from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
from pathlib import Path

FRONTMATTER_RE = re.compile(r"^---\r?\n.*?\r?\n---\r?\n", re.DOTALL)
YAML_KEY_RE = re.compile(r"^[A-Za-z0-9_-]+:\s")
DOC_INDEX_HEADING_RE = re.compile(r"^>\s*##\s+Documentation Index\s*$")
GITBOOK_MARKER_RE = re.compile(
    r"(?m)^(?:\{%|# Agent Instructions\s*$)"
)
LEADING_HEADING_RE = re.compile(r"^#\s+\S", re.MULTILINE)


def strip_frontmatter(text: str) -> str:
    if not text.startswith("---"):
        return text

    match = FRONTMATTER_RE.match(text)
    if match is not None:
        return text[match.end() :]

    # Leading --- without a closing fence: incomplete YAML vs markdown thematic break.
    lines = text.splitlines()
    if len(lines) > 1 and YAML_KEY_RE.match(lines[1]):
        raise ValueError("content starts with --- but YAML frontmatter is incomplete")
    return text


def strip_documentation_index(text: str) -> str:
    lines = text.splitlines(keepends=True)
    index = 0
    while index < len(lines) and lines[index].strip() == "":
        index += 1
    if index >= len(lines) or not DOC_INDEX_HEADING_RE.match(lines[index]):
        return "".join(lines)

    index += 1
    while index < len(lines) and lines[index].startswith(">"):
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
        raise ValueError(
            "source still looks like GitBook markdown; aborting until Mintlify cutover"
        )
    if not LEADING_HEADING_RE.search(text.lstrip()):
        raise ValueError("transformed markdown is missing a leading # heading")
    if not text.endswith("\n"):
        text += "\n"
    return text


def write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_path", type=Path)
    parser.add_argument("output_path", type=Path)
    args = parser.parse_args(argv)

    try:
        raw = args.input_path.read_text(encoding="utf-8")
        transformed = transform(raw)
        write_atomic(args.output_path, transformed)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"readme_sync_transform: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
