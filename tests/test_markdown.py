"""Tests for the Markdown parser and the label auto-fix."""

import logging
from pathlib import Path

import pytest

from tbi import check_and_fix_labels, parse_markdown

LOGGER = logging.getLogger("test")


def write(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "input.md"
    path.write_text(content, encoding="utf-8")
    return path


def test_parse_reads_the_header_and_the_cards(tasks_file: Path) -> None:
    header, cards = parse_markdown(tasks_file)

    assert header == {
        "board": "My board",
        "labels": [{"name": "backend", "color": None}, {"name": "design", "color": "purple"}],
    }
    assert cards == [
        {"title": "First card", "labels": ["backend", "design"], "content": "First content"},
        {"title": "Second card", "labels": ["backend"], "content": "Second content"},
    ]


def test_parse_rejects_a_file_without_front_matter(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="No global YAML front matter"):
        parse_markdown(write(tmp_path, "# Just a title\n"))


def test_parse_defaults_to_no_labels(tmp_path: Path) -> None:
    header, cards = parse_markdown(
        write(tmp_path, "---\nboard: B\n---\n\n---\ntitle: Card\n---\nText\n")
    )

    assert header["labels"] == []
    assert cards[0]["labels"] == []


def test_parse_skips_cards_without_title_and_corrupted_labels(tmp_path: Path) -> None:
    header, cards = parse_markdown(
        write(
            tmp_path,
            "---\nboard: B\nlabels: [\"{'name': 'x'}\", ok]\n---\n\n"
            "---\nlabels: [ok]\n---\nNo title\n\n---\ntitle: Kept\n---\nText\n",
        )
    )

    assert header["labels"] == [{"name": "ok", "color": None}]
    assert [card["title"] for card in cards] == ["Kept"]


def test_label_check_leaves_a_coherent_file_untouched(tasks_file: Path) -> None:
    before = tasks_file.read_text(encoding="utf-8")
    header, cards = parse_markdown(tasks_file)

    check_and_fix_labels(tasks_file, header, cards, LOGGER)

    assert tasks_file.read_text(encoding="utf-8") == before


def test_label_check_declares_missing_labels_in_the_file(tasks_file: Path) -> None:
    text = tasks_file.read_text(encoding="utf-8")
    tasks_file.write_text(text.replace("labels: [backend]", "labels: [backend, new]"), "utf-8")
    header, cards = parse_markdown(tasks_file)

    check_and_fix_labels(tasks_file, header, cards, LOGGER)

    fixed_header, fixed_cards = parse_markdown(tasks_file)
    assert fixed_header["labels"] == [
        {"name": "backend", "color": None},
        {"name": "design", "color": "purple"},
        {"name": "new", "color": None},
    ]
    assert fixed_cards == cards
