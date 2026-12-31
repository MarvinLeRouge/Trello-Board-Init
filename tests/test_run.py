"""Tests for the import itself, against the in-memory Trello API."""

import logging
from pathlib import Path

import pytest

from conftest import FakeTrello
from tbi import BACKLOG_NAME, DEFAULT_LISTS, run


def launch(path: Path, dry_run: bool = False, board_id: str | None = None) -> bool:
    return run(path, dry_run, False, board_id, "key", "token", logging.getLogger("test"))


def names(items: list[dict]) -> list[str]:
    return [item["name"] for item in items]


def test_new_board_gets_lists_labels_and_cards(trello: FakeTrello, tasks_file: Path) -> None:
    assert launch(tasks_file)

    assert names(trello.boards) == ["My board"]
    # Trello puts each new list first, so they are created in reverse order
    assert names(trello.lists) == list(reversed(DEFAULT_LISTS))
    assert [(label["name"], label["color"]) for label in trello.labels] == [
        ("backend", "green"),
        ("design", "purple"),
    ]
    backlog = next(item for item in trello.lists if item["name"] == BACKLOG_NAME)
    label_ids = {label["name"]: label["id"] for label in trello.labels}
    assert [(c["name"], c["desc"], c["idList"], c["idLabels"]) for c in trello.cards] == [
        ("First card", "First content", backlog["id"], [label_ids["backend"], label_ids["design"]]),
        ("Second card", "Second content", backlog["id"], [label_ids["backend"]]),
    ]


@pytest.mark.parametrize("board_id", [None, "b1"])
def test_existing_board_is_reused(
    trello: FakeTrello, tasks_file: Path, board_id: str | None
) -> None:
    trello.boards = [{"id": "b1", "name": "My board", "closed": False}]
    trello.lists = [{"id": "l1", "name": BACKLOG_NAME, "idBoard": "b1"}]
    trello.labels = [
        {"id": "unnamed", "name": "", "color": "red", "idBoard": "b1"},
        {"id": "lab1", "name": "backend", "color": "sky", "idBoard": "b1"},
    ]

    assert launch(tasks_file, board_id=board_id)

    assert ("POST", "boards") not in trello.writes
    assert trello.writes.count(("POST", "lists")) == len(DEFAULT_LISTS) - 1
    assert names(trello.labels) == ["", "backend", "design"]
    assert {card["idList"] for card in trello.cards} == {"l1"}
    assert trello.cards[1]["idLabels"] == ["lab1"]


def test_closed_board_with_the_same_name_is_not_reused(
    trello: FakeTrello, tasks_file: Path
) -> None:
    trello.boards = [{"id": "old", "name": "My board", "closed": True}]

    assert launch(tasks_file)

    assert ("POST", "boards") in trello.writes


@pytest.mark.parametrize("board_exists", [True, False])
def test_dry_run_writes_nothing(
    trello: FakeTrello, tasks_file: Path, board_exists: bool
) -> None:
    if board_exists:
        trello.boards = [{"id": "b1", "name": "My board", "closed": False}]

    assert launch(tasks_file, dry_run=True)

    assert trello.writes == []


def test_second_import_is_refused_without_creating_cards(
    trello: FakeTrello, tasks_file: Path
) -> None:
    assert launch(tasks_file)

    assert not launch(tasks_file)

    assert names(trello.cards) == ["First card", "Second card"]


@pytest.mark.parametrize(
    "content",
    [
        pytest.param("no front matter", id="unreadable"),
        pytest.param("---\nlabels: []\n---\n\n---\ntitle: A\n---\nText\n", id="no board"),
        pytest.param("---\nboard: B\n---\n", id="no cards"),
        pytest.param(
            "---\nboard: B\n---\n\n---\ntitle: A\n---\nx\n\n---\ntitle: A\n---\ny\n",
            id="duplicate titles",
        ),
    ],
)
def test_invalid_file_is_refused(trello: FakeTrello, tasks_file: Path, content: str) -> None:
    tasks_file.write_text(content, encoding="utf-8")

    assert not launch(tasks_file)

    assert trello.writes == []


@pytest.mark.parametrize(
    "route",
    [
        ("GET", "boards"),
        ("POST", "boards"),
        ("GET", "lists"),
        ("POST", "lists"),
        ("GET", "labels"),
        ("GET", "cards"),
    ],
)
def test_api_failure_stops_before_any_card(
    trello: FakeTrello, tasks_file: Path, route: tuple[str, str]
) -> None:
    trello.failing = {route}

    assert not launch(tasks_file)

    assert ("POST", "cards") not in trello.writes


def test_unknown_board_id_is_refused(trello: FakeTrello, tasks_file: Path) -> None:
    assert not launch(tasks_file, board_id="missing")

    assert trello.writes == []


def test_label_failure_is_reported_but_cards_are_created(
    trello: FakeTrello, tasks_file: Path
) -> None:
    trello.failing = {("POST", "labels")}

    assert not launch(tasks_file)

    assert [card["idLabels"] for card in trello.cards] == [[], []]


def test_card_failure_does_not_stop_the_next_cards(trello: FakeTrello, tasks_file: Path) -> None:
    trello.failing = {("POST", "cards")}

    assert not launch(tasks_file)

    assert trello.writes.count(("POST", "cards")) == 2


def test_one_existing_card_is_enough_to_refuse_the_import(
    trello: FakeTrello, tasks_file: Path
) -> None:
    trello.boards = [{"id": "b1", "name": "My board", "closed": False}]
    trello.lists = [{"id": "l1", "name": BACKLOG_NAME, "idBoard": "b1"}]
    trello.cards = [{"id": "c1", "name": "Second card", "idList": "l1"}]

    assert not launch(tasks_file)

    assert ("POST", "cards") not in trello.writes


def test_undeclared_label_is_created_and_set_on_its_card(
    trello: FakeTrello, tasks_file: Path
) -> None:
    text = tasks_file.read_text(encoding="utf-8")
    tasks_file.write_text(text.replace("labels: [backend]", "labels: [new]"), encoding="utf-8")

    assert launch(tasks_file)

    new_label = next(label for label in trello.labels if label["name"] == "new")
    assert trello.cards[1]["idLabels"] == [new_label["id"]]


def test_colors_rotate_over_new_labels_only(trello: FakeTrello, tasks_file: Path) -> None:
    trello.boards = [{"id": "b1", "name": "My board", "closed": False}]
    trello.labels = [{"id": "lab1", "name": "backend", "color": "sky", "idBoard": "b1"}]
    text = tasks_file.read_text(encoding="utf-8")
    tasks_file.write_text(text.replace("  - backend\n", "  - backend\n  - one\n  - two\n"), "utf-8")

    assert launch(tasks_file)

    assert {label["name"]: label["color"] for label in trello.labels} == {
        "backend": "sky",
        "one": "green",
        "two": "yellow",
        "design": "purple",
    }


def test_default_label_cleanup_failure_is_not_fatal(trello: FakeTrello, tasks_file: Path) -> None:
    trello.failing = {("DELETE", "labels")}

    assert launch(tasks_file)

    assert len(trello.cards) == 2
