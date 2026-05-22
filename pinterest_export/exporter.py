"""Turn a board's pins into a local snapshot: image files + metadata."""

from __future__ import annotations

import csv
import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

import requests

from .client import PinterestClient


def _slugify(value: str, fallback: str) -> str:
    value = (value or "").strip().lower()
    value = re.sub(r"[^\w\s-]", "", value)
    value = re.sub(r"[\s_-]+", "-", value).strip("-")
    return value[:60] or fallback


def pick_best_image(media: dict | None) -> tuple[str | None, str | None]:
    """Return (url, size_label) for the highest-resolution image of a pin.

    Pinterest returns ``media.images`` as a dict keyed by size labels such as
    ``"150x150"``, ``"600x"``, ``"1200x"`` and sometimes ``"originals"``. We
    prefer ``originals``; otherwise we pick the largest declared width.
    """
    if not media:
        return None, None
    images = media.get("images") or {}
    if not images:
        return None, None

    if "originals" in images and images["originals"].get("url"):
        return images["originals"]["url"], "originals"

    def width_of(label: str, info: dict) -> int:
        if isinstance(info, dict) and info.get("width"):
            return int(info["width"])
        m = re.match(r"(\d+)", label)  # e.g. "1200x" -> 1200
        return int(m.group(1)) if m else 0

    best_label = max(images, key=lambda lbl: width_of(lbl, images[lbl]))
    return images[best_label].get("url"), best_label


@dataclass
class ExportStats:
    pins: int = 0
    images_downloaded: int = 0
    images_skipped: int = 0
    errors: list[str] = field(default_factory=list)


def export_board(
    client: PinterestClient,
    board: dict,
    out_dir: Path,
    download_images: bool = True,
    page_size: int = 100,
) -> ExportStats:
    board_id = board["id"]
    board_slug = _slugify(board.get("name", ""), board_id)

    snapshot_dir = out_dir / board_slug
    images_dir = snapshot_dir / "images"
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    if download_images:
        images_dir.mkdir(parents=True, exist_ok=True)

    stats = ExportStats()
    records: list[dict] = []
    dl_session = requests.Session()

    print(f"Exporting board {board.get('name')!r} ({board_id}) -> {snapshot_dir}")

    for index, pin in enumerate(client.iter_board_pins(board_id, page_size=page_size), start=1):
        stats.pins += 1
        image_url, size_label = pick_best_image(pin.get("media"))

        local_path = ""
        if download_images and image_url:
            ext = _ext_from_url(image_url)
            filename = f"{index:04d}_{pin['id']}{ext}"
            target = images_dir / filename
            if target.exists():
                stats.images_skipped += 1
                local_path = str(target.relative_to(snapshot_dir))
            else:
                try:
                    _download(dl_session, image_url, target)
                    stats.images_downloaded += 1
                    local_path = str(target.relative_to(snapshot_dir))
                    print(f"  [{index}] saved {filename}")
                except Exception as exc:  # noqa: BLE001 - keep going on per-pin errors
                    msg = f"pin {pin['id']}: {exc}"
                    stats.errors.append(msg)
                    print(f"  [{index}] ERROR {msg}")

        records.append(
            {
                "index": index,
                "pin_id": pin.get("id"),
                "title": pin.get("title"),
                "description": pin.get("description"),
                "alt_text": pin.get("alt_text"),
                "link": pin.get("link"),
                "created_at": pin.get("created_at"),
                "board_id": pin.get("board_id"),
                "pinterest_url": f"https://www.pinterest.com/pin/{pin.get('id')}/",
                "image_url": image_url,
                "image_size": size_label,
                "local_image": local_path,
            }
        )

    _write_metadata(snapshot_dir, board, records, stats)
    return stats


def _ext_from_url(url: str) -> str:
    path = url.split("?")[0]
    for ext in (".jpg", ".jpeg", ".png", ".gif", ".webp"):
        if path.lower().endswith(ext):
            return ext
    return ".jpg"


def _download(session: requests.Session, url: str, target: Path, retries: int = 3) -> None:
    for attempt in range(retries):
        try:
            resp = session.get(url, timeout=60, stream=True)
            resp.raise_for_status()
            with open(target, "wb") as fh:
                for chunk in resp.iter_content(chunk_size=8192):
                    fh.write(chunk)
            return
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)


def _write_metadata(snapshot_dir: Path, board: dict, records: list[dict], stats: ExportStats) -> None:
    manifest = {
        "board": {
            "id": board.get("id"),
            "name": board.get("name"),
            "description": board.get("description"),
            "pin_count": board.get("pin_count"),
            "url": f"https://www.pinterest.com/?boardId={board.get('id')}",
        },
        "exported_pins": len(records),
        "images_downloaded": stats.images_downloaded,
        "images_skipped": stats.images_skipped,
        "errors": stats.errors,
        "pins": records,
    }
    (snapshot_dir / "metadata.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))

    csv_path = snapshot_dir / "metadata.csv"
    fieldnames = list(records[0].keys()) if records else ["index", "pin_id"]
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    print(f"\nWrote metadata.json and metadata.csv to {snapshot_dir}")
