"""Tests for the Markdown parser and the label auto-fix."""

import logging
from pathlib import Path

import pytest
import yaml

from trello_board_init.markdown import check_and_fix_labels, parse_markdown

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


def test_parse_keeps_horizontal_rules_in_the_card_content(tmp_path: Path) -> None:
    content = "before\n\n---\n\nmiddle\n\n---\nNote: not a card\n---\nafter"
    _, cards = parse_markdown(
        write(
            tmp_path,
            f"---\nboard: B\n---\n\n---\ntitle: A\n---\n{content}\n\n---\ntitle: C\n---\nlast\n",
        )
    )

    assert [(card["title"], card["content"]) for card in cards] == [("A", content), ("C", "last")]


def test_parse_keeps_invalid_yaml_between_rules_as_content(tmp_path: Path) -> None:
    content = "before\n\n---\n[link: {broken\n---\nafter"
    _, cards = parse_markdown(
        write(tmp_path, f"---\nboard: B\n---\n\n---\ntitle: A\n---\n{content}\n")
    )

    assert [card["content"] for card in cards] == [content]


def test_parse_still_rejects_a_card_with_an_invalid_header(tmp_path: Path) -> None:
    with pytest.raises(yaml.YAMLError):
        parse_markdown(
            write(tmp_path, "---\nboard: B\n---\n\n---\ntitle: Fix: the bug\n---\nText\n")
        )


def test_parse_accepts_an_empty_labels_field(tmp_path: Path) -> None:
    _, cards = parse_markdown(
        write(tmp_path, "---\nboard: B\n---\n\n---\ntitle: A\nlabels:\n---\nText\n")
    )

    assert cards[0]["labels"] == []


def test_label_check_writes_backslashes_as_is(tmp_path: Path) -> None:
    path = write(tmp_path, "---\nboard: B\n---\n\n---\ntitle: A\nlabels: ['a\\d\\1']\n---\nText\n")
    header, cards = parse_markdown(path)

    check_and_fix_labels(path, header, cards, LOGGER)

    fixed_header, _ = parse_markdown(path)
    assert fixed_header["labels"] == [{"name": "a\\d\\1", "color": None}]


@pytest.mark.parametrize(
    "content",
    [
        pytest.param("a\n\n---\n\nlabels: red", id="blank line after the rule"),
        pytest.param("a\n\n---\n\ntitle: of my book", id="blank line then title"),
        pytest.param("a\n\n---\nlabels: see below", id="blank line before the next card"),
    ],
)
def test_parse_never_loses_the_card_after_a_rule(tmp_path: Path, content: str) -> None:
    _, cards = parse_markdown(
        write(
            tmp_path,
            f"---\nboard: B\n---\n\n---\ntitle: A\n---\n{content}\n\n---\ntitle: C\n---\nlast\n",
        )
    )

    assert [(card["title"], card["content"]) for card in cards] == [("A", content), ("C", "last")]


@pytest.mark.parametrize(
    "card_header",
    [
        pytest.param("---\nlabels: [x]\ntitle: Second\n---", id="labels first"),
        pytest.param("---\nnote: n\n\ntitle: Second\nlabels: [x]\n---", id="inner blank line"),
        pytest.param("---  \ntitle : Second\nlabels : [x]\n---  ", id="extra spaces"),
        pytest.param("---\n  title: Second\n  labels: [x]\n---", id="indented"),
        pytest.param('---\n"title": Second\n"labels": [x]\n---', id="quoted keys"),
        pytest.param("---\n{title: Second, labels: [x]}\n---", id="inline mapping"),
    ],
)
def test_parse_accepts_every_yaml_style_of_card_header(tmp_path: Path, card_header: str) -> None:
    _, cards = parse_markdown(
        write(
            tmp_path,
            f"---\nboard: B\n---\n\n---\ntitle: First\n---\none\n\n{card_header}\ntwo\n",
        )
    )

    assert [(card["title"], card["labels"], card["content"]) for card in cards] == [
        ("First", [], "one"),
        ("Second", ["x"], "two"),
    ]


def test_parse_does_not_merge_a_card_without_title_into_the_previous_one(tmp_path: Path) -> None:
    _, cards = parse_markdown(
        write(
            tmp_path,
            "---\nboard: B\n---\n\n---\ntitle: A\n---\none\n\n---\nlabels: [x]\n---\nignored\n",
        )
    )

    assert [(card["title"], card["content"]) for card in cards] == [("A", "one")]


def test_parse_ends_a_card_header_only_on_a_bare_rule(tmp_path: Path) -> None:
    _, cards = parse_markdown(
        write(tmp_path, "---\nboard: B\n---\n\n---\ntitle: A\n--- text\nbody\n")
    )

    assert cards == []


def test_parse_keeps_a_rule_followed_by_a_blank_line_right_before_a_card(tmp_path: Path) -> None:
    _, cards = parse_markdown(
        write(
            tmp_path,
            "---\nboard: B\n---\n\n---\ntitle: A\n---\na\n\n---\n\nlabels: red\n"
            "---\ntitle: C\n---\nlast\n",
        )
    )

    assert [(card["title"], card["content"]) for card in cards] == [
        ("A", "a\n\n---\n\nlabels: red"),
        ("C", "last"),
    ]
