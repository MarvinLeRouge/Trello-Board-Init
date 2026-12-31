"""Markdown task file: parsing and label auto-fix."""

from __future__ import annotations

import logging
import re
from pathlib import Path

import yaml

FRONT_MATTER_RE = re.compile(r"^---\s*\n(.*?)\n---", re.DOTALL)
# A block between two "---" lines is a card header only if it has a title or labels field
# and no blank line next to its "---" lines: any other "---" is a horizontal rule,
# kept in the card content
CARD_HEADER_RE = re.compile(
    r"""
    ^---[ \t]*\n
    (?=[ \t]*\S)                                  # no blank line after the opening
    (?=(?:(?!---[ \t]*$).*\n)*?                   # a title or labels field, quoted or not
       [ \t{"']*(?:title|labels)["']?[ \t]*:)
    ((?:(?!---[ \t]*$).*\n)*                      # the YAML block
       (?!---[ \t]*$)(?=[ \t]*\S).*\n)           # no blank line before the closing
    ---[ \t]*$
    """,
    re.MULTILINE | re.VERBOSE,
)


def parse_markdown(filepath: Path) -> tuple[dict, list[dict]]:
    """
    Parse the markdown file.
    Returns (header, cards) where:
      header = { board, labels: [...] }
      cards  = [ { title, labels: [...], content } ]
    """
    raw = filepath.read_text(encoding="utf-8")
    match = FRONT_MATTER_RE.match(raw)
    if not match:
        raise ValueError("No global YAML front matter found at the top of the file.")

    return _parse_header(match.group(1)), _parse_cards(raw[match.end() :].strip())


def _parse_header(text: str) -> dict:
    header = yaml.safe_load(text)
    if not isinstance(header, dict):
        raise ValueError("The global header must contain 'field: value' lines.")
    # YAML reads some values as dates or numbers, which the API client cannot send
    if header.get("board") is not None:
        header["board"] = str(header["board"])
    labels = header.get("labels")
    header["labels"] = _normalize_labels(labels) if isinstance(labels, list) else []
    return header


def _normalize_labels(raw: list) -> list[dict]:
    result = []
    for label in raw:
        if isinstance(label, dict):
            color = label.get("color")
            result.append(
                {
                    "name": str(label.get("name", "")).strip(),
                    "color": str(color) if color else None,
                }
            )
        elif isinstance(label, str) and label.startswith("{"):
            # Corrupted entry: a mapping written as text
            continue
        else:
            result.append({"name": str(label).strip(), "color": None})
    return result


def _parse_cards(text: str) -> list[dict]:
    headers = list(CARD_HEADER_RE.finditer(text))
    ends = [m.start() for m in headers[1:]] + [len(text)]
    cards = []
    for m, end in zip(headers, ends, strict=False):
        card = _parse_card(m.group(1), text[m.end() : end].strip())
        if card:
            cards.append(card)
    return cards


def _parse_card(header: str, content: str) -> dict | None:
    """Return the card, or None when it has no title."""
    meta = yaml.safe_load(header)
    if not isinstance(meta, dict):
        raise ValueError(f"Invalid card header: {meta!r}")
    if not meta.get("title"):
        return None
    labels = meta.get("labels") or []
    if not isinstance(labels, list):
        raise ValueError(f"The labels of card '{meta['title']}' must be a list.")
    return {
        "title": str(meta["title"]).strip(),
        "labels": [str(label).strip() for label in labels],
        "content": content,
    }


def check_and_fix_labels(
    filepath: Path, header: dict, cards: list[dict], logger: logging.Logger
) -> dict:
    """
    Collect all labels used in cards.
    If any are missing from the header, add them and rewrite the file.
    Returns updated header.
    """
    declared_names = {label["name"] for label in header["labels"]}
    used_names = set()
    for card in cards:
        used_names.update(card["labels"])

    missing = used_names - declared_names
    if not missing:
        logger.info("✅ Label coherence OK — all card labels are declared in header.")
        return header

    logger.warning(f"⚠️  Labels used in cards but missing from header: {sorted(missing)}")
    logger.info("   → Auto-fixing header in the markdown file...")

    for name in sorted(missing):
        header["labels"].append({"name": name, "color": None})

    # A plain string without a color, a mapping with one
    serialized_labels = []
    for label in header["labels"]:
        if label.get("color"):
            serialized_labels.append({"name": label["name"], "color": label["color"]})
        else:
            serialized_labels.append(label["name"])

    raw = filepath.read_text(encoding="utf-8")
    new_header_yaml = yaml.dump(
        {"board": header.get("board"), "labels": serialized_labels},
        default_flow_style=False,
        allow_unicode=True,
    ).strip()
    new_front = f"---\n{new_header_yaml}\n---"
    updated = FRONT_MATTER_RE.sub(lambda _: new_front, raw, count=1)
    filepath.write_text(updated, encoding="utf-8")
    logger.info(f"   → File updated. Added labels: {sorted(missing)}")

    return header
