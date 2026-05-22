"""OAuth2 authorization-code flow for the Pinterest v5 API.

Pinterest v5 uses the standard authorization-code grant:

1. Send the user to ``https://www.pinterest.com/oauth/`` with the app id, the
   requested scopes and a ``redirect_uri`` that matches the app config.
2. Pinterest redirects back to ``redirect_uri`` with a ``?code=...`` query param.
3. Exchange that code at ``POST {api_base}/oauth/token`` using HTTP Basic auth
   (``app_id:app_secret``) for an access token + refresh token.

This module spins up a tiny one-shot local web server to capture the redirect,
so the whole dance happens on the developer's machine with no manual copying.
"""

from __future__ import annotations

import base64
import secrets
import threading
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

import requests

from .config import Settings, persist_env

AUTHORIZE_URL = "https://www.pinterest.com/oauth/"


class _CallbackHandler(BaseHTTPRequestHandler):
    """Captures the ``code`` (or ``error``) from Pinterest's redirect."""

    # Populated by the flow before the server starts serving.
    expected_state: str = ""
    result: dict = {}

    def do_GET(self):  # noqa: N802 (http.server API)
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)
        _CallbackHandler.result = {k: v[0] for k, v in params.items()}

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()

        if "code" in params and params.get("state", [""])[0] == self.expected_state:
            body = "<h2>Authorization complete.</h2><p>You can close this tab and return to the terminal.</p>"
        else:
            body = "<h2>Authorization failed.</h2><p>Check the terminal for details.</p>"
        self.wfile.write(body.encode("utf-8"))

    def log_message(self, *_args):  # silence the default stderr logging
        return


def build_authorize_url(settings: Settings, state: str) -> str:
    query = urllib.parse.urlencode(
        {
            "client_id": settings.app_id,
            "redirect_uri": settings.redirect_uri,
            "response_type": "code",
            "scope": settings.scopes,
            "state": state,
        }
    )
    return f"{AUTHORIZE_URL}?{query}"


def _basic_auth_header(settings: Settings) -> str:
    raw = f"{settings.app_id}:{settings.app_secret}".encode()
    return "Basic " + base64.b64encode(raw).decode()


def exchange_code_for_token(settings: Settings, code: str) -> dict:
    """Trade an authorization code for tokens."""
    resp = requests.post(
        f"{settings.api_base}/oauth/token",
        headers={
            "Authorization": _basic_auth_header(settings),
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": settings.redirect_uri,
        },
        timeout=30,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Token exchange failed ({resp.status_code}): {resp.text}")
    return resp.json()


def refresh_access_token(settings: Settings) -> dict:
    """Use the stored refresh token to mint a fresh access token."""
    if not settings.refresh_token:
        raise RuntimeError("No refresh token available. Run authorize.py first.")
    resp = requests.post(
        f"{settings.api_base}/oauth/token",
        headers={
            "Authorization": _basic_auth_header(settings),
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data={
            "grant_type": "refresh_token",
            "refresh_token": settings.refresh_token,
        },
        timeout=30,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Token refresh failed ({resp.status_code}): {resp.text}")
    payload = resp.json()
    _save_tokens(payload)
    return payload


def _save_tokens(payload: dict) -> None:
    updates = {}
    if payload.get("access_token"):
        updates["PINTEREST_ACCESS_TOKEN"] = payload["access_token"]
    # Pinterest issues continuous refresh tokens; only overwrite if a new one
    # is returned.
    if payload.get("refresh_token"):
        updates["PINTEREST_REFRESH_TOKEN"] = payload["refresh_token"]
    if updates:
        persist_env(updates)


def run_oauth_flow(settings: Settings, timeout_seconds: int = 300) -> dict:
    """Run the full local OAuth dance and persist the resulting tokens."""
    if not settings.app_id or not settings.app_secret:
        raise RuntimeError(
            "PINTEREST_APP_ID / PINTEREST_APP_SECRET are not set. "
            "Copy .env.example to .env and fill them in."
        )

    parsed = urllib.parse.urlparse(settings.redirect_uri)
    host = parsed.hostname or "localhost"
    port = parsed.port or 80

    state = secrets.token_urlsafe(16)
    _CallbackHandler.expected_state = state
    _CallbackHandler.result = {}

    server = HTTPServer((host, port), _CallbackHandler)
    server.timeout = timeout_seconds

    auth_url = build_authorize_url(settings, state)
    print("\nOpening your browser to authorize the app...")
    print("If it does not open automatically, visit this URL:\n")
    print(auth_url + "\n")
    webbrowser.open(auth_url)

    # Serve exactly one request (the redirect), bounded by the timeout.
    thread = threading.Thread(target=server.handle_request)
    thread.start()
    thread.join(timeout_seconds)
    server.server_close()

    result = _CallbackHandler.result
    if "error" in result:
        raise RuntimeError(f"Authorization error: {result.get('error')} - {result.get('error_description')}")
    if "code" not in result:
        raise RuntimeError("Timed out waiting for the OAuth redirect. Try again.")
    if result.get("state") != state:
        raise RuntimeError("State mismatch on OAuth redirect (possible CSRF). Aborting.")

    payload = exchange_code_for_token(settings, result["code"])
    _save_tokens(payload)
    return payload
