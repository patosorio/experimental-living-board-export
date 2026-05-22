"""Thin client over the Pinterest v5 REST API.

Handles bearer auth, ``bookmark``-based pagination and 429 rate-limit backoff.
"""

from __future__ import annotations

import time
from typing import Iterator

import requests

from .config import Settings

# Fields we want back for each pin. ``media`` carries the image URLs.
PIN_FIELDS = "id,created_at,title,description,alt_text,link,board_id,media,note"

# A conservative subset that is always valid even if the API trims fields.
PIN_FIELDS_SAFE = "id,created_at,title,description,link,board_id,media"


class PinterestClient:
    def __init__(self, settings: Settings, max_retries: int = 5):
        if not settings.access_token:
            raise RuntimeError(
                "No access token. Run `python authorize.py` or set "
                "PINTEREST_ACCESS_TOKEN in .env."
            )
        self.settings = settings
        self.max_retries = max_retries
        self.session = requests.Session()
        self.session.headers.update(
            {"Authorization": f"Bearer {settings.access_token}"}
        )

    # -- low level ---------------------------------------------------------
    def _get(self, path: str, params: dict | None = None) -> dict:
        url = f"{self.settings.api_base}{path}"
        attempt = 0
        while True:
            resp = self.session.get(url, params=params, timeout=30)
            if resp.status_code == 429 and attempt < self.max_retries:
                # Respect Retry-After when present, otherwise exponential backoff.
                wait = int(resp.headers.get("Retry-After", 2 ** attempt))
                print(f"  rate limited; waiting {wait}s...")
                time.sleep(wait)
                attempt += 1
                continue
            if resp.status_code == 401:
                raise PermissionError(
                    "401 Unauthorized. Your access token is missing/expired. "
                    "Re-run `python authorize.py` or refresh the token."
                )
            if resp.status_code >= 400:
                raise RuntimeError(f"GET {path} failed ({resp.status_code}): {resp.text}")
            return resp.json()

    def _paginate(self, path: str, params: dict | None = None) -> Iterator[dict]:
        params = dict(params or {})
        while True:
            data = self._get(path, params)
            for item in data.get("items", []):
                yield item
            bookmark = data.get("bookmark")
            if not bookmark:
                break
            params["bookmark"] = bookmark

    # -- high level --------------------------------------------------------
    def list_boards(self) -> list[dict]:
        return list(self._paginate("/boards", {"page_size": 100}))

    def find_board(self, name_or_id: str) -> dict:
        """Resolve a board by exact id, or by case-insensitive name match."""
        boards = self.list_boards()
        for board in boards:
            if board.get("id") == name_or_id:
                return board
        lowered = name_or_id.strip().lower()
        matches = [b for b in boards if (b.get("name") or "").strip().lower() == lowered]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            ids = ", ".join(b["id"] for b in matches)
            raise RuntimeError(f"Multiple boards named '{name_or_id}': {ids}. Use the id.")
        available = ", ".join(f"{b.get('name')!r} ({b['id']})" for b in boards) or "(none)"
        raise RuntimeError(f"No board matching '{name_or_id}'. Available: {available}")

    def iter_board_pins(self, board_id: str, page_size: int = 100) -> Iterator[dict]:
        params = {"page_size": min(page_size, 100), "pin_fields": PIN_FIELDS}
        try:
            yield from self._paginate(f"/boards/{board_id}/pins", params)
        except RuntimeError as exc:
            # If the rich field set is rejected, retry with the safe subset.
            if "pin_fields" in str(exc) or "400" in str(exc):
                params["pin_fields"] = PIN_FIELDS_SAFE
                yield from self._paginate(f"/boards/{board_id}/pins", params)
            else:
                raise
