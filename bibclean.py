#!/usr/bin/env python3

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path


FIELD_ORDER = [
    "author",
    "editor",
    "title",
    "journal",
    "booktitle",
    "series",
    "year",
    "volume",
    "number",
    "pages",
    "publisher",
    "address",
    "school",
    "institution",
    "doi",
    "url",
    "isbn",
    "issn",
    "keywords",
    "note",
]


@dataclass(frozen=True)
class Entry:
    kind: str
    key: str
    fields: dict[str, str]


def split_entries(text: str) -> list[str]:
    entries: list[str] = []
    index = 0
    while index < len(text):
        at = text.find("@", index)
        if at == -1:
            break

        match = re.match(r"@\s*[A-Za-z]+\s*([({])", text[at:])
        if not match:
            index = at + 1
            continue

        opener = match.group(1)
        closer = "}" if opener == "{" else ")"
        cursor = at + match.end()
        depth = 1
        in_quote = False
        escaped = False

        while cursor < len(text):
            char = text[cursor]
            if char == "\\" and not escaped:
                escaped = True
                cursor += 1
                continue
            if char == '"' and not escaped:
                in_quote = not in_quote
            elif not in_quote:
                if char == opener:
                    depth += 1
                elif char == closer:
                    depth -= 1
                    if depth == 0:
                        entries.append(text[at : cursor + 1])
                        index = cursor + 1
                        break
            escaped = False
            cursor += 1
        else:
            raise ValueError("Unclosed BibTeX entry starting at character %d" % at)

    return entries


def parse_entry(raw: str) -> Entry:
    header = re.match(r"@\s*([A-Za-z]+)\s*([({])", raw)
    if not header:
        raise ValueError("Invalid BibTeX entry header")

    kind = header.group(1).lower()
    body = raw[header.end() : -1].strip()
    key, field_blob = split_key_and_fields(body)
    fields = parse_fields(field_blob)
    return Entry(kind=kind, key=normalize_key(key), fields=fields)


def split_key_and_fields(body: str) -> tuple[str, str]:
    depth = 0
    in_quote = False
    escaped = False
    for index, char in enumerate(body):
        if char == "\\" and not escaped:
            escaped = True
            continue
        if char == '"' and not escaped:
            in_quote = not in_quote
        elif not in_quote:
            if char in "{(":
                depth += 1
            elif char in "})":
                depth -= 1
            elif char == "," and depth == 0:
                return body[:index], body[index + 1 :]
        escaped = False
    return body, ""


def parse_fields(blob: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for chunk in split_top_level(blob):
        if not chunk.strip():
            continue
        if "=" not in chunk:
            continue
        name, value = chunk.split("=", 1)
        clean_name = normalize_field_name(name)
        if clean_name:
            fields[clean_name] = normalize_value(value)
    return fields


def split_top_level(blob: str) -> list[str]:
    chunks: list[str] = []
    start = 0
    depth = 0
    in_quote = False
    escaped = False

    for index, char in enumerate(blob):
        if char == "\\" and not escaped:
            escaped = True
            continue
        if char == '"' and not escaped:
            in_quote = not in_quote
        elif not in_quote:
            if char in "{(":
                depth += 1
            elif char in "})":
                depth -= 1
            elif char == "," and depth == 0:
                chunks.append(blob[start:index])
                start = index + 1
        escaped = False

    chunks.append(blob[start:])
    return chunks


def normalize_key(key: str) -> str:
    return re.sub(r"\s+", "", key.strip())


def normalize_field_name(name: str) -> str:
    return re.sub(r"[^a-z0-9_-]", "", name.strip().lower())


def normalize_value(value: str) -> str:
    value = value.strip().rstrip(",").strip()
    if not value:
        return "{}"

    if value[0] == "{" and value[-1:] == "}":
        return "{" + collapse_spaces(value[1:-1]) + "}"
    if value[0] == '"' and value[-1:] == '"':
        return '"' + collapse_spaces(value[1:-1]) + '"'

    return collapse_spaces(value)


def collapse_spaces(value: str) -> str:
    value = re.sub(r"\s+", " ", value.strip())
    value = re.sub(r"\s*--\s*", "--", value)
    return value


def ordered_fields(fields: dict[str, str]) -> list[tuple[str, str]]:
    known = [(name, fields[name]) for name in FIELD_ORDER if name in fields]
    remaining = sorted((name, value) for name, value in fields.items() if name not in FIELD_ORDER)
    return known + remaining


def format_entry(entry: Entry) -> str:
    lines = [f"@{entry.kind}{{{entry.key},"]
    items = ordered_fields(entry.fields)
    for index, (name, value) in enumerate(items):
        suffix = "," if index < len(items) - 1 else ""
        lines.append(f"  {name} = {value}{suffix}")
    lines.append("}")
    return "\n".join(lines)


def clean_bibtex(text: str, sort_by: str = "key") -> str:
    entries = [parse_entry(raw) for raw in split_entries(text)]
    if sort_by == "year":
        entries.sort(key=lambda entry: (entry.fields.get("year", "{}"), entry.key.lower()))
    else:
        entries.sort(key=lambda entry: entry.key.lower())
    return "\n\n".join(format_entry(entry) for entry in entries) + ("\n" if entries else "")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Normalize BibTeX references.")
    parser.add_argument("input", type=Path, help="Path to a .bib file")
    parser.add_argument("-o", "--output", type=Path, help="Write cleaned BibTeX to this file")
    parser.add_argument("--sort", choices=["key", "year"], default="key", help="Entry sort order")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        cleaned = clean_bibtex(args.input.read_text(encoding="utf-8"), sort_by=args.sort)
    except OSError as exc:
        parser.error(str(exc))
    except ValueError as exc:
        parser.error(str(exc))

    if args.output:
        args.output.write_text(cleaned, encoding="utf-8")
    else:
        sys.stdout.write(cleaned)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
