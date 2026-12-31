"""Shared fixtures: an in-memory Trello API and a sample task file."""

import json
import logging
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
import requests

TASKS = """---
board: My board
labels:
  - backend
  - name: design
    color: purple
---

---
title: First card
labels: [backend, design]
---
First content

---
title: Second card
labels: [backend]
---
Second content
"""


class FakeTrello:
    """Answers the Trello routes used by the CLI, without any network access."""

    def __init__(self) -> None:
        self.boards: list[dict] = []
        self.lists: list[dict] = []
        self.labels: list[dict] = []
        self.cards: list[dict] = []
        self.failing: set[tuple[str, str]] = set()
        self.answers: dict[tuple[str, str], object] = {}
        self.writes: list[tuple[str, str]] = []

    def handle(self, method: str, path: str, fields: list[str], body: dict) -> tuple[int, object]:
        parts = path.removeprefix("/1/").strip("/").split("/")
        resource = parts[-1] if method == "GET" and len(parts) == 3 else parts[0]
        if method != "GET":
            self.writes.append((method, resource))
        if (method, resource) in self.failing:
            return 500, None
        if (method, resource) in self.answers:
            return 200, self.answers[method, resource]
        collection: list[dict] = getattr(self, resource)
        if method == "GET" and len(parts) == 2:
            found = next((item for item in collection if item["id"] == parts[1]), None)
            return (200, found) if found else (404, None)
        if method == "GET":
            parent_key = {"boards": "idBoard", "lists": "idList"}.get(parts[0])
            children = [
                item for item in collection if not parent_key or item[parent_key] == parts[1]
            ]
            # Like Trello, return only the requested fields
            return 200, [{key: item.get(key) for key in ("id", *fields)} for item in children]
        if method == "DELETE":
            collection[:] = [item for item in collection if item["id"] != parts[1]]
            return 200, {}
        created = {"id": f"{resource}-{len(self.writes)}", **body}
        collection.append(created)
        if resource == "boards":
            # Trello gives every new board unnamed default labels
            self.labels.append(
                {"id": "default-label", "name": "", "color": "green", "idBoard": created["id"]}
            )
        return 200, created


@pytest.fixture(autouse=True)
def trello(monkeypatch: pytest.MonkeyPatch) -> FakeTrello:
    """Always active, so that no test can reach the network or the real .env file."""
    monkeypatch.setattr("tbi.load_dotenv", lambda: None)
    fake = FakeTrello()

    def send(self, request, **kwargs):
        body = json.loads(request.body) if request.body else {}
        url = urlsplit(request.url)
        fields = parse_qs(url.query).get("fields", [""])[0].split(",")
        status, payload = fake.handle(request.method, url.path, fields, body)
        response = requests.Response()
        response.status_code = status
        response.url = request.url
        response.request = request
        response._content = json.dumps(payload).encode()
        return response

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    return fake


@pytest.fixture
def tasks_file(tmp_path: Path) -> Path:
    path = tmp_path / "tasks.md"
    path.write_text(TASKS, encoding="utf-8")
    return path


@pytest.fixture(autouse=True)
def reset_cli_logger() -> Iterator[None]:
    """The CLI adds handlers to a global logger: remove them between tests."""
    yield
    logger = logging.getLogger("trello_import")
    for handler in logger.handlers[:]:
        handler.close()
        logger.removeHandler(handler)
