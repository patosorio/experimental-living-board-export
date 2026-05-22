# Pinterest Board Export

Snapshot a Pinterest board to your local disk via the official **Pinterest API v5**:
download the highest-resolution image of every pin and save a `metadata.json`
+ `metadata.csv` describing each pin (title, description, link, pin id, image URL).

Works with a Pinterest **business account** in *trial access*, which is enough
to read your own boards and pins.

## 1. Create a Pinterest app and get credentials

1. Go to <https://developers.pinterest.com/> and open **My apps** (the screen
   you saw). Click **Connect app** and create one.
2. In the app settings, add a **Redirect URI** of exactly:

   ```
   http://localhost:8085/callback
   ```

3. Copy the app's **App ID** and **App secret key**.
4. Make sure the app has the scopes `boards:read` and `pins:read` available.

> Trial access lets you read your own account's boards/pins. Reading other
> users' public boards requires standard access, which needs Pinterest review.

## 2. Configure

```bash
cd pinterest-board-export
python -m venv .venv && source .venv/bin/activate   # optional
pip install -r requirements.txt

cp .env.example .env
# edit .env -> set PINTEREST_APP_ID and PINTEREST_APP_SECRET
```

## 3. Authorize (one time)

```bash
python authorize.py
```

This opens your browser, you approve the app, and the access + refresh tokens
are written back into `.env` automatically. (A one-shot local web server on
`localhost:8085` captures the redirect — no copy/paste needed.)

If you already have an access token from elsewhere, you can skip this step and
just paste it into `PINTEREST_ACCESS_TOKEN` in `.env`.

## 4. Export

```bash
# See which boards your account has:
python export_board.py --list

# Export everything from a board (images + metadata):
python export_board.py --board "My Board Name"

# Or by board id:
python export_board.py --board 1234567890123456789

# Metadata only, no image downloads:
python export_board.py --board "My Board Name" --no-images
```

Output lands in `exports/<board-slug>/`:

```
exports/my-board-name/
├── images/
│   ├── 0001_<pin_id>.jpg
│   ├── 0002_<pin_id>.jpg
│   └── ...
├── metadata.json    # full manifest incl. per-pin records and any errors
└── metadata.csv     # same records, spreadsheet-friendly
```

## How it works

- `pinterest_export/auth.py` — OAuth2 authorization-code flow + token refresh.
- `pinterest_export/client.py` — v5 client with bearer auth, `bookmark`
  pagination, and 429 rate-limit backoff.
- `pinterest_export/exporter.py` — picks the largest image per pin
  (`media.images.originals` or the widest available size), downloads it, and
  writes the metadata files.
- `export_board.py` / `authorize.py` — command-line entry points.

## Notes & gotchas

- **Pagination uses a `bookmark` cursor**, not a URL. Each response carries a
  `bookmark` token that you pass back as the `bookmark` query param until it
  comes back empty. (The common mistake is treating it like a "next URL".)
- **Image URLs live under `media.images`**, requested via the `pin_fields`
  query param. The largest size is usually `originals` or `1200x`.
- Re-running an export **skips images already downloaded**, so it's safe to
  resume.
- Tokens and the `exports/` folder are git-ignored.
