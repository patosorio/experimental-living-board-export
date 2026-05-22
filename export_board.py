#!/usr/bin/env python3
"""Export a Pinterest board's images and metadata to a local snapshot.

Examples:
    python export_board.py --list                       # show your boards
    python export_board.py --board "Interior Ideas"      # export by name
    python export_board.py --board 1234567890123456789   # export by id
    python export_board.py --board "Interior Ideas" --no-images   # metadata only
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pinterest_export.client import PinterestClient
from pinterest_export.config import PROJECT_ROOT, Settings


def main() -> int:
    parser = argparse.ArgumentParser(description="Export a Pinterest board (images + metadata).")
    parser.add_argument("--board", help="Board name (case-insensitive) or board id.")
    parser.add_argument("--list", action="store_true", help="List your boards and exit.")
    parser.add_argument(
        "--out",
        default=str(PROJECT_ROOT / "exports"),
        help="Output directory (default: ./exports).",
    )
    parser.add_argument("--no-images", action="store_true", help="Write metadata only; skip downloads.")
    parser.add_argument("--page-size", type=int, default=100, help="Pins per API page (max 100).")
    args = parser.parse_args()

    settings = Settings.load()
    try:
        client = PinterestClient(settings)
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.list:
        boards = client.list_boards()
        if not boards:
            print("No boards found for this account.")
            return 0
        print(f"{'BOARD ID':<22}  PINS   NAME")
        for b in boards:
            print(f"{b['id']:<22}  {str(b.get('pin_count', '?')):<5}  {b.get('name')}")
        return 0

    if not args.board:
        parser.error("provide --board NAME_OR_ID (or use --list to see your boards)")

    # Imported here so --list/--help work even before all deps are needed.
    from pinterest_export.exporter import export_board

    try:
        board = client.find_board(args.board)
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    stats = export_board(
        client,
        board,
        out_dir=Path(args.out),
        download_images=not args.no_images,
        page_size=args.page_size,
    )

    print("\nDone.")
    print(f"  pins exported:      {stats.pins}")
    print(f"  images downloaded:  {stats.images_downloaded}")
    print(f"  images skipped:     {stats.images_skipped}")
    if stats.errors:
        print(f"  errors:             {len(stats.errors)} (see metadata.json)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
