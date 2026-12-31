"""Trello API client."""

from __future__ import annotations

import logging
from typing import Any

import requests


class TrelloClient:
    BASE = "https://api.trello.com/1"

    def __init__(self, api_key: str, token: str, logger: logging.Logger, dry_run: bool = False):
        # Never in the URL: requests puts it in its error messages, which are logged
        self.authorization = f'OAuth oauth_consumer_key="{api_key}", oauth_token="{token}"'
        self.logger = logger
        self.dry_run = dry_run

    def _authorize(self, request: requests.PreparedRequest) -> requests.PreparedRequest:
        """Set the credentials through `auth=`: a plain header would be replaced by ~/.netrc."""
        request.headers["Authorization"] = self.authorization
        return request

    @staticmethod
    def _checked(item: Any, *fields: str) -> dict:
        """Reject an answer without the expected fields as an API error."""
        if not isinstance(item, dict) or any(field not in item for field in fields):
            raise requests.RequestException("unexpected answer from Trello")
        return item

    def _get_items(self, path: str, fields: str) -> list[dict]:
        items = self._get(path, {"fields": fields})
        if not isinstance(items, list):
            raise requests.RequestException("unexpected answer from Trello")
        return [self._checked(item, "id", "name") for item in items]

    def _get(self, path: str, params: dict) -> Any:
        r = requests.get(f"{self.BASE}{path}", params=params, auth=self._authorize)
        r.raise_for_status()
        return r.json()

    def _post(self, path: str, data: dict) -> dict:
        if self.dry_run:
            return {}
        r = requests.post(f"{self.BASE}{path}", auth=self._authorize, json=data)
        r.raise_for_status()
        return self._checked(r.json(), "id")

    def get_boards(self) -> list[dict]:
        return self._get_items("/members/me/boards", "id,name,closed")

    def get_board(self, board_id: str) -> dict:
        return self._checked(self._get(f"/boards/{board_id}", {"fields": "id,name"}), "id")

    def create_board(self, name: str) -> dict:
        return self._post("/boards/", {"name": name, "defaultLists": "false"})

    def get_lists(self, board_id: str) -> list[dict]:
        return self._get_items(f"/boards/{board_id}/lists", "id,name")

    def create_list(self, board_id: str, name: str) -> dict:
        return self._post("/lists", {"name": name, "idBoard": board_id})

    def create_label(self, board_id: str, name: str, color: str | None) -> dict:
        return self._post("/labels", {"name": name, "color": color, "idBoard": board_id})

    def get_labels(self, board_id: str) -> list[dict]:
        return self._get_items(f"/boards/{board_id}/labels", "id,name,color")

    def delete_label(self, label_id: str) -> None:
        if self.dry_run:
            return
        r = requests.delete(f"{self.BASE}/labels/{label_id}", auth=self._authorize)
        r.raise_for_status()

    def get_cards(self, list_id: str) -> list[dict]:
        return self._get_items(f"/lists/{list_id}/cards", "id,name")

    def create_card(self, list_id: str, title: str, desc: str, label_ids: list[str]) -> dict:
        return self._post(
            "/cards",
            {
                "name": title,
                "desc": desc,
                "idList": list_id,
                "idLabels": label_ids,
            },
        )
