"""Configuration loading and persistence.

Reads settings from environment variables (optionally populated from a local
``.env`` file via python-dotenv) and provides a small helper to persist tokens
obtained from the OAuth flow back into the ``.env`` file.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

try:  # python-dotenv is optional at runtime.
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - graceful fallback
    def load_dotenv(*_args, **_kwargs):  # type: ignore
        return False


# Project root is the parent of this package directory.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_ROOT / ".env"

DEFAULT_API_BASE = "https://api.pinterest.com/v5"
DEFAULT_REDIRECT_URI = "http://localhost:8085/callback"
DEFAULT_SCOPES = "boards:read,pins:read,user_accounts:read"


@dataclass
class Settings:
    """All configuration the tool needs."""

    app_id: str = ""
    app_secret: str = ""
    redirect_uri: str = DEFAULT_REDIRECT_URI
    scopes: str = DEFAULT_SCOPES
    access_token: str = ""
    refresh_token: str = ""
    api_base: str = DEFAULT_API_BASE

    @classmethod
    def load(cls) -> "Settings":
        load_dotenv(ENV_PATH)
        return cls(
            app_id=os.getenv("PINTEREST_APP_ID", "").strip(),
            app_secret=os.getenv("PINTEREST_APP_SECRET", "").strip(),
            redirect_uri=os.getenv("PINTEREST_REDIRECT_URI", DEFAULT_REDIRECT_URI).strip(),
            scopes=os.getenv("PINTEREST_SCOPES", DEFAULT_SCOPES).strip(),
            access_token=os.getenv("PINTEREST_ACCESS_TOKEN", "").strip(),
            refresh_token=os.getenv("PINTEREST_REFRESH_TOKEN", "").strip(),
            api_base=os.getenv("PINTEREST_API_BASE", DEFAULT_API_BASE).strip().rstrip("/"),
        )


def persist_env(updates: dict[str, str]) -> None:
    """Write/replace ``KEY=value`` lines in the local ``.env`` file.

    Creates ``.env`` (copying from ``.env.example`` when present) if it does not
    yet exist. Only the supplied keys are touched; everything else is preserved.
    """
    if not ENV_PATH.exists():
        example = PROJECT_ROOT / ".env.example"
        ENV_PATH.write_text(example.read_text() if example.exists() else "")

    lines = ENV_PATH.read_text().splitlines()
    remaining = dict(updates)

    for i, line in enumerate(lines):
        match = re.match(r"\s*([A-Z0-9_]+)\s*=", line)
        if match and match.group(1) in remaining:
            key = match.group(1)
            lines[i] = f"{key}={remaining.pop(key)}"

    for key, value in remaining.items():
        lines.append(f"{key}={value}")

    ENV_PATH.write_text("\n".join(lines) + "\n")
