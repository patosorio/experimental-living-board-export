#!/usr/bin/env python3
"""Run the Pinterest OAuth2 flow and save tokens to .env.

Usage:
    python authorize.py
"""

from __future__ import annotations

import sys

from pinterest_export.auth import run_oauth_flow
from pinterest_export.config import Settings


def main() -> int:
    settings = Settings.load()
    try:
        payload = run_oauth_flow(settings)
    except Exception as exc:  # noqa: BLE001
        print(f"\nAuthorization failed: {exc}", file=sys.stderr)
        return 1

    scopes = payload.get("scope", "(unknown)")
    print("\nSuccess. Access token saved to .env.")
    print(f"Granted scopes: {scopes}")
    print("Now run, for example:  python export_board.py --board \"My Board Name\"")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
