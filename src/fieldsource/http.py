"""Shared HTTP session: identifies the bot, retries politely, spaces out requests."""
from __future__ import annotations

import os
import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Squiggle asks bots to identify themselves with contact details.
# Set FIELDSOURCE_CONTACT (for example an email) as a GitHub Actions secret.
USER_AGENT = "FieldSource fantasy rankings" + (
    f" - {os.environ['FIELDSOURCE_CONTACT']}" if os.environ.get("FIELDSOURCE_CONTACT") else ""
)

_MIN_GAP_SECONDS = float(os.environ.get("FIELDSOURCE_REQUEST_GAP", "0.3"))
_last_request = 0.0


def session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    retry = Retry(total=4, backoff_factor=1.5, status_forcelist=(429, 500, 502, 503, 504),
                  allowed_methods=("GET", "POST"))
    s.mount("https://", HTTPAdapter(max_retries=retry))
    return s


def get_json(s: requests.Session, url: str, **kwargs):
    """GET a URL and return its JSON, waiting a moment between calls."""
    global _last_request
    wait = _MIN_GAP_SECONDS - (time.monotonic() - _last_request)
    if wait > 0:
        time.sleep(wait)
    resp = s.get(url, timeout=30, **kwargs)
    _last_request = time.monotonic()
    resp.raise_for_status()
    return resp.json()
