"""Import of a task file into a Trello board, for real or as a dry-run."""

from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import requests
import yaml

from trello_board_init.client import TrelloClient
from trello_board_init.markdown import check_and_fix_labels, parse_markdown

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


class ImportStopped(Exception):
    """The import cannot go on. The reason has already been logged."""


def run(
    filepath: Path,
    dry_run: bool,
    force: bool,
    board_id_override: str | None,
    api_key: str,
    token: str,
    logger: logging.Logger,
) -> bool:
    """Import the file and return True when everything succeeded."""
    start = time.time()
    prefix = "[DRY-RUN] " if dry_run else ""

    logger.info("=" * 60)
    logger.info(f"{prefix}Starting trello_import — file: {filepath.name}")
    logger.info("=" * 60)

    try:
        logger.info(f"{prefix}Passe 0 — Parsing & validation")
        header, cards = _load_tasks(filepath, board_id_override, logger)
        client = TrelloClient(api_key, token, logger, dry_run=dry_run)

        logger.info(f"{prefix}Passe 1 — Board")
        if board_id_override:
            board_id, board_status = _use_board(client, board_id_override, logger)
        else:
            board_id, board_status = _find_or_create_board(client, header["board"], logger)

        if dry_run:
            _log_plan(header["labels"], cards, logger)
            stats = {}
        else:
            stats = _import_tasks(client, board_id, board_status, header["labels"], cards, logger)
    except ImportStopped:
        return False

    logger.info("")
    logger.info("=" * 60)
    logger.info(f"{prefix}RÉSUMÉ")
    logger.info("=" * 60)
    logger.info(f"  Board             : {board_status}")
    if dry_run:
        logger.info(f"  Cartes planifiées : {len(cards)}")
        logger.info(f"  Labels planifiés  : {len(header['labels'])}")
    else:
        logger.info(f"  Labels créés      : {stats['labels_created']}")
        logger.info(f"  Labels existants  : {stats['labels_existing']}")
        logger.info(f"  Cartes créées     : {stats['cards_created']}")
        logger.info(f"  Cartes ignorées   : {stats['cards_skipped']}")
        logger.info(f"  Erreurs           : {stats['errors']}")
    logger.info(f"  Durée             : {time.time() - start:.2f}s")
    logger.info("=" * 60)

    return not stats.get("errors")


@contextmanager
def _stop_on_api_error(message: str, logger: logging.Logger) -> Iterator[None]:
    try:
        yield
    except requests.RequestException as e:
        logger.error(f"❌ {message}: {e}")
        raise ImportStopped from e


# --- Task file ---


def _load_tasks(
    filepath: Path, board_id_override: str | None, logger: logging.Logger
) -> tuple[dict, list[dict]]:
    try:
        header, cards = parse_markdown(filepath)
    except (OSError, ValueError, yaml.YAMLError) as e:
        logger.error(f"❌ Failed to parse markdown: {e}")
        raise ImportStopped from e

    if not header.get("board") and not board_id_override:
        logger.error("❌ No 'board' name in header and no --board-id provided.")
        raise ImportStopped

    if not cards:
        logger.error("❌ No cards found in the file.")
        raise ImportStopped

    logger.info(f"   Board   : {header.get('board', '(using --board-id)')}")
    logger.info(f"   Labels  : {header['labels']}")
    logger.info(f"   Cards   : {len(cards)} found")

    header = check_and_fix_labels(filepath, header, cards, logger)
    _refuse_duplicate_titles(cards, logger)
    return header, cards


def _refuse_duplicate_titles(cards: list[dict], logger: logging.Logger) -> None:
    titles = [c["title"] for c in cards]
    duplicates = {t for t in titles if titles.count(t) > 1}
    if duplicates:
        logger.error(f"❌ Duplicate card titles in file: {duplicates}")
        logger.error("   → Fix your markdown file before proceeding.")
        raise ImportStopped
    logger.info("✅ No duplicate card titles in file.")


# --- Board: each function returns (board id, status shown in the summary) ---


def _use_board(client: TrelloClient, board_id: str, logger: logging.Logger) -> tuple[str, str]:
    with _stop_on_api_error(f"Cannot fetch board {board_id}", logger):
        board = client.get_board(board_id)
    logger.info(f"✅ Using existing board '{board.get('name')}' (--board-id)")
    return board["id"], "existing (--board-id)"


def _find_or_create_board(
    client: TrelloClient, name: str, logger: logging.Logger
) -> tuple[str, str]:
    with _stop_on_api_error("Cannot fetch boards", logger):
        boards = client.get_boards()

    existing = next((b for b in boards if b["name"] == name and not b.get("closed")), None)
    if existing:
        logger.info(f"✅ Board '{name}' already exists — reusing.")
        return existing["id"], "existing"

    if client.dry_run:
        logger.info(f"[DRY-RUN] 🏗️  Would create board '{name}'")
        return "DRY_RUN_BOARD_ID", "would be created"

    with _stop_on_api_error("Failed to create board", logger):
        board = client.create_board(name)
    logger.info(f"🏗️  Board '{name}' created.")
    return board["id"], "created"


# --- Dry-run ---


def _log_plan(labels: list[dict], cards: list[dict], logger: logging.Logger) -> None:
    """Log what the real import would do after the board step."""
    logger.info(f"[DRY-RUN] 📋 Would ensure lists {DEFAULT_LISTS} exist.")

    logger.info("[DRY-RUN] Passe 2 — Labels")
    color_index = 0
    for label in labels:
        color = label.get("color")
        if not color:
            color = TRELLO_COLORS[color_index % len(TRELLO_COLORS)]
            color_index += 1
        logger.info(f"[DRY-RUN] 🏷️  Would ensure label '{label['name']}' (color: {color}).")

    logger.info("[DRY-RUN] Passe 3 — Cards")
    for i, card in enumerate(cards, 1):
        logger.info(
            f"[DRY-RUN] 🃏 Would create card {i}/{len(cards)}: '{card['title']}' "
            f"[labels: {card['labels']}]"
        )


# --- Real import ---


def _import_tasks(
    client: TrelloClient,
    board_id: str,
    board_status: str,
    labels: list[dict],
    cards: list[dict],
    logger: logging.Logger,
) -> dict[str, int]:
    """Create the lists, labels and cards, and return the counters of the summary."""
    stats = {
        "labels_created": 0,
        "labels_existing": 0,
        "cards_created": 0,
        "cards_skipped": 0,
        "errors": 0,
    }
    backlog_id = _ensure_lists(client, board_id, logger)
    if board_status == "created":
        _clean_default_labels(client, board_id, logger)

    logger.info("Passe 2 — Labels")
    label_ids = _ensure_labels(client, board_id, labels, stats, logger)

    logger.info("Passe 3 — Cards")
    _refuse_existing_cards(client, backlog_id, cards, logger)
    _create_cards(client, backlog_id, cards, label_ids, stats, logger)
    return stats


def _ensure_lists(client: TrelloClient, board_id: str, logger: logging.Logger) -> str:
    """Create the missing default lists and return the id of the backlog."""
    with _stop_on_api_error("Failed to get/create lists", logger):
        list_ids = {item["name"]: item["id"] for item in client.get_lists(board_id)}
        # Trello puts each new list first
        for name in reversed(DEFAULT_LISTS):
            if name in list_ids:
                logger.info(f"✅ List '{name}' already exists.")
            else:
                list_ids[name] = client.create_list(board_id, name)["id"]
                logger.info(f"➕ List '{name}' created.")
    return list_ids[BACKLOG_NAME]


def _clean_default_labels(client: TrelloClient, board_id: str, logger: logging.Logger) -> None:
    """Delete the unnamed labels that Trello adds to a new board. A failure is not blocking."""
    logger.info("Passe 1.5 — Cleaning default board labels")
    try:
        for label in client.get_labels(board_id):
            if not label.get("name"):
                client.delete_label(label["id"])
                logger.info(f"🗑️  Deleted default empty label '{label['id']}'")
    except requests.RequestException as e:
        logger.warning(f"⚠️  Could not clean default labels: {e}")


def _ensure_labels(
    client: TrelloClient,
    board_id: str,
    labels: list[dict],
    stats: dict[str, int],
    logger: logging.Logger,
) -> dict[str, str]:
    """Create the missing labels and return the label ids by name."""
    with _stop_on_api_error("Cannot fetch labels", logger):
        existing = {label["name"]: label for label in client.get_labels(board_id) if label["name"]}

    label_ids = {}
    color_index = 0
    for label in labels:
        name = label["name"]
        # Priority: declared color, then color on the board, then automatic rotation
        color = label.get("color") or existing.get(name, {}).get("color")
        if not color:
            color = TRELLO_COLORS[color_index % len(TRELLO_COLORS)]
            color_index += 1

        if name in existing:
            label_ids[name] = existing[name]["id"]
            logger.info(f"✅ Label '{name}' already exists (color: {existing[name].get('color')}).")
            stats["labels_existing"] += 1
            continue
        try:
            label_ids[name] = client.create_label(board_id, name, color)["id"]
            logger.info(f"➕ Label '{name}' created (color: {color}).")
            stats["labels_created"] += 1
        except requests.RequestException as e:
            logger.error(f"❌ Failed to create label '{name}': {e}")
            stats["errors"] += 1
    return label_ids


def _refuse_existing_cards(
    client: TrelloClient, list_id: str, cards: list[dict], logger: logging.Logger
) -> None:
    """Idempotence: stop before creating anything if one of the cards already exists."""
    with _stop_on_api_error("Cannot fetch existing cards", logger):
        existing_titles = {c["name"] for c in client.get_cards(list_id)}

    would_duplicate = [c["title"] for c in cards if c["title"] in existing_titles]
    if would_duplicate:
        logger.error("❌ Cards already exist in Backlog (idempotence check — aborting):")
        for title in would_duplicate:
            logger.error(f"   • {title}")
        logger.error("   → Remove or rename duplicates in your markdown file.")
        raise ImportStopped


def _create_cards(
    client: TrelloClient,
    list_id: str,
    cards: list[dict],
    label_ids: dict[str, str],
    stats: dict[str, int],
    logger: logging.Logger,
) -> None:
    for i, card in enumerate(cards, 1):
        card_label_ids = [label_ids[name] for name in card["labels"] if name in label_ids]
        try:
            client.create_card(list_id, card["title"], card["content"], card_label_ids)
            logger.info(f"✅ Card {i}/{len(cards)} '{card['title']}' created.")
            stats["cards_created"] += 1
        except requests.RequestException as e:
            logger.error(f"❌ Card {i}/{len(cards)} '{card['title']}' failed: {e}")
            stats["errors"] += 1
