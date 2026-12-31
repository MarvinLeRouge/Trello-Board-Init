#!/usr/bin/env python3
"""
trello_import.py — Import a Markdown todo list into Trello.

Usage:
    python trello_import.py tasks.md              # dry-run then confirm
    python trello_import.py tasks.md --force      # dry-run then auto-confirm
    python trello_import.py tasks.md --dry-run    # dry-run only, no prompt
    python trello_import.py tasks.md --board-id BOARD_ID  # use existing board
"""

from __future__ import annotations

import argparse
import logging
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import requests
import yaml
from dotenv import load_dotenv

DEFAULT_LISTS = ["📥 Backlog", "📅 Cette semaine", "🔄 En cours", "✅ Done"]
BACKLOG_NAME = DEFAULT_LISTS[0]
TRELLO_COLORS = [
    "green",
    "yellow",
    "orange",
    "red",
    "purple",
    "blue",
    "sky",
    "lime",
    "pink",
    "black",
]

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------


def setup_logging(log_path: Path) -> logging.Logger:
    logger = logging.getLogger("trello_import")
    logger.setLevel(logging.DEBUG)

    fmt = logging.Formatter(
        "%(asctime)s  %(levelname)-8s  %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    )

    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)

    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)

    logger.addHandler(ch)
    logger.addHandler(fh)
    return logger


# ---------------------------------------------------------------------------
# Markdown parser
# ---------------------------------------------------------------------------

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

    # Extract global header (first front matter block)
    match = FRONT_MATTER_RE.match(raw)
    if not match:
        raise ValueError("No global YAML front matter found at the top of the file.")

    header = yaml.safe_load(match.group(1))
    if not isinstance(header, dict):
        raise ValueError("The global header must contain 'field: value' lines.")
    # YAML reads some values as dates or numbers, which the API client cannot send
    if header.get("board") is not None:
        header["board"] = str(header["board"])
    if not isinstance(header.get("labels"), list):
        header["labels"] = []

    def normalize_labels(raw: list) -> list[dict]:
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
                # Cas corrompu — ignorer silencieusement ou logger un warning
                continue
            else:
                result.append({"name": str(label).strip(), "color": None})
        return result

    header["labels"] = normalize_labels(header["labels"])
    rest = raw[match.end() :].strip()

    # Extract individual cards
    headers = list(CARD_HEADER_RE.finditer(rest))
    ends = [m.start() for m in headers[1:]] + [len(rest)]
    cards = []
    for m, end in zip(headers, ends, strict=False):
        meta = yaml.safe_load(m.group(1))
        content = rest[m.end() : end].strip()
        if not isinstance(meta, dict):
            raise ValueError(f"Invalid card header: {meta!r}")
        if not meta.get("title"):
            continue
        card_labels = meta.get("labels") or []
        if not isinstance(card_labels, list):
            raise ValueError(f"The labels of card '{meta['title']}' must be a list.")
        labels = [str(label).strip() for label in card_labels]
        cards.append(
            {
                "title": str(meta["title"]).strip(),
                "labels": labels,
                "content": content,
            }
        )

    return header, cards


# ---------------------------------------------------------------------------
# Coherence check + auto-fix
# ---------------------------------------------------------------------------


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

    # Sérialiser proprement : string si pas de couleur, dict imbriqué si couleur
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


# ---------------------------------------------------------------------------
# Trello API client
# ---------------------------------------------------------------------------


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

    # Et get_labels : ajouter "color" dans les fields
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


# ---------------------------------------------------------------------------
# Core logic
# ---------------------------------------------------------------------------


def run(
    filepath: Path,
    dry_run: bool,
    force: bool,
    board_id_override: str | None,
    api_key: str,
    token: str,
    logger: logging.Logger,
) -> bool:
    start = time.time()
    board_status = None
    stats = {
        "labels_created": 0,
        "labels_existing": 0,
        "cards_created": 0,
        "cards_skipped": 0,
        "errors": 0,
    }

    prefix = "[DRY-RUN] " if dry_run else ""

    logger.info("=" * 60)
    logger.info(f"{prefix}Starting trello_import — file: {filepath.name}")
    logger.info("=" * 60)

    # --- Passe 0: Parse & validate ---
    logger.info(f"{prefix}Passe 0 — Parsing & validation")
    try:
        header, cards = parse_markdown(filepath)
    except (OSError, ValueError, yaml.YAMLError) as e:
        logger.error(f"❌ Failed to parse markdown: {e}")
        return False

    if not header.get("board") and not board_id_override:
        logger.error("❌ No 'board' name in header and no --board-id provided.")
        return False

    if not cards:
        logger.error("❌ No cards found in the file.")
        return False

    logger.info(f"   Board   : {header.get('board', '(using --board-id)')}")
    logger.info(f"   Labels  : {header['labels']}")
    logger.info(f"   Cards   : {len(cards)} found")

    # Label coherence check + auto-fix
    header = check_and_fix_labels(filepath, header, cards, logger)

    # Duplicate card title check — always blocking
    titles = [c["title"] for c in cards]
    duplicates = {t for t in titles if titles.count(t) > 1}
    if duplicates:
        logger.error(f"❌ Duplicate card titles in file: {duplicates}")
        logger.error("   → Fix your markdown file before proceeding.")
        return False
    logger.info("✅ No duplicate caurgentrd titles in file.")

    client = TrelloClient(api_key, token, logger, dry_run=dry_run)

    # --- Passe 1: Board ---
    logger.info(f"{prefix}Passe 1 — Board")

    if board_id_override:
        try:
            board = client.get_board(board_id_override)
            board_id = board["id"]
            logger.info(f"✅ Using existing board '{board.get('name')}' (--board-id)")
            board_status = "existing (--board-id)"
        except requests.RequestException as e:
            logger.error(f"❌ Cannot fetch board {board_id_override}: {e}")
            return False
    else:
        board_name = header["board"]
        try:
            existing_boards = client.get_boards()
        except requests.RequestException as e:
            logger.error(f"❌ Cannot fetch boards: {e}")
            return False

        existing = next(
            (b for b in existing_boards if b["name"] == board_name and not b.get("closed")), None
        )

        if existing:
            board_id = existing["id"]
            logger.info(f"✅ Board '{board_name}' already exists — reusing.")
            board_status = "existing"
        else:
            if dry_run:
                board_id = "DRY_RUN_BOARD_ID"
                logger.info(f"[DRY-RUN] 🏗️  Would create board '{board_name}'")
                board_status = "would be created"
            else:
                try:
                    board = client.create_board(board_name)
                    board_id = board["id"]
                    logger.info(f"🏗️  Board '{board_name}' created.")
                    board_status = "created"
                except requests.RequestException as e:
                    logger.error(f"❌ Failed to create board: {e}")
                    return False

    # Backlog list
    if dry_run:
        list_id = "DRY_RUN_LIST_ID"
        logger.info(f"[DRY-RUN] 📋 Would ensure lists {DEFAULT_LISTS} exist.")
    else:
        try:
            existing_lists = client.get_lists(board_id)
            existing_names = {item["name"]: item["id"] for item in existing_lists}

            for list_name in reversed(DEFAULT_LISTS):
                if list_name not in existing_names:
                    created = client.create_list(board_id, list_name)
                    existing_names[list_name] = created["id"]
                    logger.info(f"➕ List '{list_name}' created.")
                else:
                    logger.info(f"✅ List '{list_name}' already exists.")

            list_id = existing_names[BACKLOG_NAME]
        except requests.RequestException as e:
            logger.error(f"❌ Failed to get/create lists: {e}")
            return False

    # Passe 1.5 — Nettoyage des labels par défaut (board neuf uniquement)
    if not dry_run and board_status == "created":
        logger.info("Passe 1.5 — Cleaning default board labels")
        try:
            default_labels = client.get_labels(board_id)
            for dl in default_labels:
                if not dl.get("name"):  # labels vides = labels par défaut Trello
                    client.delete_label(dl["id"])
                    logger.info(f"🗑️  Deleted default empty label '{dl['id']}'")
        except requests.RequestException as e:
            logger.warning(f"⚠️  Could not clean default labels: {e}")

    # --- Passe 2: Labels ---
    logger.info(f"{prefix}Passe 2 — Labels")
    label_map = {}

    if dry_run:
        color_index = 0
        for label in header["labels"]:
            name = label["name"]
            color = label.get("color") or TRELLO_COLORS[color_index % len(TRELLO_COLORS)]
            if not label.get("color"):
                color_index += 1
            logger.info(f"[DRY-RUN] 🏷️  Would ensure label '{name}' (color: {color}).")
            label_map[name] = f"DRY_{name}"
    else:
        try:
            existing_labels = client.get_labels(board_id)
        except requests.RequestException as e:
            logger.error(f"❌ Cannot fetch labels: {e}")
            return False

        existing_map = {label["name"]: label for label in existing_labels if label.get("name")}
        existing_color_map = {name: label.get("color") for name, label in existing_map.items()}

        color_index = 0
        for label in header["labels"]:
            name = label["name"]

            # Priorité : couleur déclarée > couleur existante sur le board > rotation auto
            color = label.get("color")
            if not color and name in existing_color_map:
                color = existing_color_map[name]
            if not color:
                color = TRELLO_COLORS[color_index % len(TRELLO_COLORS)]
                color_index += 1

            if name in existing_map:
                label_map[name] = existing_map[name]["id"]
                logger.info(
                    f"✅ Label '{name}' already exists (color: {existing_color_map[name]})."
                )
                stats["labels_existing"] += 1
            else:
                try:
                    new_label = client.create_label(board_id, name, color)
                    label_map[name] = new_label["id"]
                    logger.info(f"➕ Label '{name}' created (color: {color}).")
                    stats["labels_created"] += 1
                except requests.RequestException as e:
                    logger.error(f"❌ Failed to create label '{name}': {e}")
                    stats["errors"] += 1

    # --- Passe 3: Cards ---
    logger.info(f"{prefix}Passe 3 — Cards")

    if dry_run:
        for i, card in enumerate(cards, 1):
            logger.info(
                f"[DRY-RUN] 🃏 Would create card {i}/{len(cards)}: '{card['title']}' "
                f"[labels: {card['labels']}]"
            )
    else:
        # Idempotence: check for existing cards BEFORE creating anything
        try:
            existing_cards = client.get_cards(list_id)
        except requests.RequestException as e:
            logger.error(f"❌ Cannot fetch existing cards: {e}")
            return False

        existing_titles = {c["name"] for c in existing_cards}
        would_duplicate = [c["title"] for c in cards if c["title"] in existing_titles]

        if would_duplicate:
            logger.error("❌ Cards already exist in Backlog (idempotence check — aborting):")
            for title in would_duplicate:
                logger.error(f"   • {title}")
            logger.error("   → Remove or rename duplicates in your markdown file.")
            return False

        for i, card in enumerate(cards, 1):
            label_ids = [label_map[name] for name in card["labels"] if name in label_map]
            try:
                client.create_card(list_id, card["title"], card["content"], label_ids)
                logger.info(f"✅ Card {i}/{len(cards)} '{card['title']}' created.")
                stats["cards_created"] += 1
            except requests.RequestException as e:
                logger.error(f"❌ Card {i}/{len(cards)} '{card['title']}' failed: {e}")
                stats["errors"] += 1

    # --- Summary ---
    elapsed = time.time() - start
    logger.info("")
    logger.info("=" * 60)
    logger.info(f"{prefix}RÉSUMÉ")
    logger.info("=" * 60)
    logger.info(f"  Board             : {board_status or '(dry-run)'}")
    if not dry_run:
        logger.info(f"  Labels créés      : {stats['labels_created']}")
        logger.info(f"  Labels existants  : {stats['labels_existing']}")
        logger.info(f"  Cartes créées     : {stats['cards_created']}")
        logger.info(f"  Cartes ignorées   : {stats['cards_skipped']}")
        logger.info(f"  Erreurs           : {stats['errors']}")
    else:
        logger.info(f"  Cartes planifiées : {len(cards)}")
        logger.info(f"  Labels planifiés  : {len(header['labels'])}")
    logger.info(f"  Durée             : {elapsed:.2f}s")
    logger.info("=" * 60)

    return stats["errors"] == 0


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description="Import a Markdown todo list into Trello.")
    parser.add_argument("file", type=Path, help="Path to the markdown file")
    parser.add_argument(
        "--dry-run", action="store_true", help="Validate only, do not create anything"
    )
    parser.add_argument(
        "--force", action="store_true", help="Skip confirmation prompt after dry-run"
    )
    parser.add_argument(
        "--board-id", dest="board_id", default=None, help="Use an existing Trello board ID"
    )
    args = parser.parse_args()

    if not args.file.exists():
        print(f"❌ File not found: {args.file}")
        sys.exit(1)

    load_dotenv()
    api_key = os.getenv("TRELLO_API_KEY")
    token = os.getenv("TRELLO_TOKEN")
    if not api_key or not token:
        print("❌ TRELLO_API_KEY and TRELLO_TOKEN must be set in .env")
        sys.exit(1)
    # HTTP errors quote a malformed header in full, credentials included
    if not all(value.isascii() and value.isprintable() for value in (api_key, token)):
        print(
            "❌ TRELLO_API_KEY or TRELLO_TOKEN contains invalid characters (line break, accent...)"
        )
        sys.exit(1)

    log_filename = f"tbi_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    log_path = Path("logs") / log_filename
    logger = setup_logging(log_path)
    logger.info(f"Log file: {log_path}")

    # Always run dry-run first
    logger.info(">>> Running dry-run first...")
    dry_ok = run(
        filepath=args.file,
        dry_run=True,
        force=args.force,
        board_id_override=args.board_id,
        api_key=api_key,
        token=token,
        logger=logger,
    )

    if not dry_ok:
        logger.error("❌ Dry-run failed. Fix the errors above before proceeding.")
        sys.exit(1)

    logger.info("✅ Dry-run passed.")

    # If --dry-run flag, stop here
    if args.dry_run:
        logger.info("--dry-run flag set. Stopping here.")
        sys.exit(0)

    # Confirmation prompt (unless --force)
    if not args.force:
        print("\n" + "=" * 60)
        print("Dry-run OK. Proceed with real creation? (y/N) ", end="")
        answer = input().strip().lower()
        if answer != "y":
            logger.info("Aborted by user.")
            print("Aborted.")
            sys.exit(0)

    # Real run
    logger.info(">>> Starting real import...")
    success = run(
        filepath=args.file,
        dry_run=False,
        force=args.force,
        board_id_override=args.board_id,
        api_key=api_key,
        token=token,
        logger=logger,
    )

    if not success:
        logger.error("❌ Import completed with errors. Check the log.")
        sys.exit(1)

    logger.info("🎉 Import completed successfully.")
    sys.exit(0)


if __name__ == "__main__":
    main()
