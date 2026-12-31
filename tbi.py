#!/usr/bin/env python3
"""
tbi.py — Import a Markdown todo list into Trello.

Usage:
    uv run tbi.py tasks.md                      # dry-run then confirm
    uv run tbi.py tasks.md --force              # dry-run then auto-confirm
    uv run tbi.py tasks.md --dry-run            # dry-run only, no prompt
    uv run tbi.py tasks.md --board-id BOARD_ID  # use existing board
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from trello_board_init.importer import run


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


def parse_arguments() -> argparse.Namespace:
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
    return parser.parse_args()


def load_credentials() -> tuple[str, str]:
    """Return the API key and the token, or exit when they are missing or malformed."""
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
    return api_key, token


def confirm() -> bool:
    print("\n" + "=" * 60)
    print("Dry-run OK. Proceed with real creation? (y/N) ", end="")
    return input().strip().lower() == "y"


def main() -> None:
    args = parse_arguments()

    if not args.file.exists():
        print(f"❌ File not found: {args.file}")
        sys.exit(1)

    api_key, token = load_credentials()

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

    if not args.force and not confirm():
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
