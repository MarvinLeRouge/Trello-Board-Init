"""Tests for the Trello API client."""

import logging
from collections.abc import Callable
from pathlib import Path

import pytest
import requests

import tbi
from tbi import TrelloClient

API_KEY = "fake-api-key"
TOKEN = "fake-token"


@pytest.fixture
def client() -> TrelloClient:
    return TrelloClient(API_KEY, TOKEN, logging.getLogger("test"))


@pytest.fixture
def sent_requests(monkeypatch: pytest.MonkeyPatch) -> list[requests.PreparedRequest]:
    """Answer 401 to every request without touching the network, and record it."""
    sent: list[requests.PreparedRequest] = []

    def send(self, request, **kwargs):
        sent.append(request)
        response = requests.Response()
        response.status_code = 401
        response.reason = "Unauthorized"
        response.url = request.url
        response.request = request
        return response

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    return sent


@pytest.mark.parametrize(
    "call",
    [
        pytest.param(lambda c: c.get_boards(), id="get"),
        pytest.param(lambda c: c.create_board("Board"), id="post"),
        pytest.param(lambda c: c.delete_label("label-id"), id="delete"),
    ],
)
def test_credentials_are_sent_in_the_header_and_never_in_the_error(
    client: TrelloClient,
    sent_requests: list[requests.PreparedRequest],
    call: Callable[[TrelloClient], object],
) -> None:
    with pytest.raises(requests.HTTPError) as error:
        call(client)

    assert API_KEY not in str(error.value)
    assert TOKEN not in str(error.value)
    assert sent_requests[0].headers["Authorization"] == (
        f'OAuth oauth_consumer_key="{API_KEY}", oauth_token="{TOKEN}"'
    )


def test_netrc_does_not_replace_the_trello_credentials(
    client: TrelloClient,
    sent_requests: list[requests.PreparedRequest],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    netrc = tmp_path / "netrc"
    netrc.write_text("default login someone password secret\n")
    monkeypatch.setenv("NETRC", str(netrc))

    with pytest.raises(requests.HTTPError):
        client.get_boards()

    assert sent_requests[0].headers["Authorization"].startswith("OAuth ")


@pytest.mark.parametrize("bad_token", ["fake-token\r", "fake\ntoken", "fake-tok\u20acn"])
def test_main_rejects_malformed_credentials_without_printing_them(
    sent_requests: list[requests.PreparedRequest],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    bad_token: str,
) -> None:
    tasks = tmp_path / "tasks.md"
    tasks.write_text("---\nboard: Board\n---\n\n---\ntitle: Card\n---\nContent\n")
    (tmp_path / "logs").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(tbi, "load_dotenv", lambda: None)
    monkeypatch.setenv("TRELLO_API_KEY", API_KEY)
    monkeypatch.setenv("TRELLO_TOKEN", bad_token)
    monkeypatch.setattr("sys.argv", ["tbi.py", str(tasks), "--dry-run"])

    with pytest.raises(SystemExit) as exit_info:
        tbi.main()

    output = "".join(capsys.readouterr())
    assert exit_info.value.code == 1
    assert "invalid characters" in output
    assert API_KEY not in output
    assert "fake" not in output
    assert sent_requests == []
