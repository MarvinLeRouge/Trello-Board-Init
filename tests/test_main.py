"""Tests for the command line: arguments, confirmation prompt and exit codes."""

from pathlib import Path

import pytest
from conftest import FakeTrello

import tbi


@pytest.fixture
def cli(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, trello: FakeTrello, tasks_file: Path):
    """Run main() in a temporary directory and return its exit code."""
    (tmp_path / "logs").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TRELLO_API_KEY", "key")
    monkeypatch.setenv("TRELLO_TOKEN", "token")

    def no_prompt() -> str:
        raise AssertionError("unexpected confirmation prompt")

    monkeypatch.setattr("builtins.input", no_prompt)

    def call(*arguments: str) -> int:
        monkeypatch.setattr("sys.argv", ["tbi.py", *arguments])
        with pytest.raises(SystemExit) as exit_info:
            tbi.main()
        code = exit_info.value.code
        assert isinstance(code, int)
        return code

    return call


def test_dry_run_stops_without_prompting(cli, trello: FakeTrello, tmp_path: Path) -> None:
    assert cli("tasks.md", "--dry-run") == 0

    assert trello.writes == []
    assert "Dry-run passed" in next((tmp_path / "logs").glob("tbi_*.log")).read_text("utf-8")


@pytest.mark.parametrize(("answer", "cards"), [("y", 2), (" Y ", 2), ("n", 0), ("", 0)])
def test_cards_are_created_only_after_confirmation(
    cli, trello: FakeTrello, monkeypatch: pytest.MonkeyPatch, answer: str, cards: int
) -> None:
    monkeypatch.setattr("builtins.input", lambda: answer)

    assert cli("tasks.md") == 0

    assert len(trello.cards) == cards


def test_force_skips_the_prompt(cli, trello: FakeTrello) -> None:
    assert cli("tasks.md", "--force") == 0

    assert len(trello.cards) == 2


def test_board_id_targets_that_board(cli, trello: FakeTrello) -> None:
    trello.boards = [{"id": "b1", "name": "Another name", "closed": False}]

    assert cli("tasks.md", "--force", "--board-id", "b1") == 0

    assert ("POST", "boards") not in trello.writes
    assert {item["idBoard"] for item in trello.lists} == {"b1"}


def test_missing_file_is_refused(cli) -> None:
    assert cli("missing.md") == 1


@pytest.mark.parametrize("variable", ["TRELLO_API_KEY", "TRELLO_TOKEN"])
def test_missing_credentials_are_refused(
    cli, monkeypatch: pytest.MonkeyPatch, variable: str
) -> None:
    monkeypatch.delenv(variable)

    assert cli("tasks.md") == 1


def test_failed_dry_run_stops_the_import(cli, trello: FakeTrello, tmp_path: Path) -> None:
    trello.failing = {("GET", "boards")}

    assert cli("tasks.md", "--force") == 1

    assert trello.writes == []
    log = next((tmp_path / "logs").glob("tbi_*.log")).read_text("utf-8")
    assert "Starting real import" not in log


def test_failed_import_exits_with_an_error(cli, trello: FakeTrello) -> None:
    trello.failing = {("POST", "cards")}

    assert cli("tasks.md", "--force") == 1
