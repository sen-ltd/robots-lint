"""Fetch robots.txt content from a local path or an http(s) URL."""

from __future__ import annotations

import os
from typing import Optional

import httpx


class FetchError(Exception):
    pass


def load(source: str, *, client: Optional[httpx.Client] = None) -> str:
    """Read `source` (file path or http(s):// URL) and return its text."""
    if source.startswith(("http://", "https://")):
        owned = client is None
        c = client or httpx.Client(follow_redirects=True, timeout=10.0)
        try:
            resp = c.get(source, headers={"User-Agent": "robots-lint/0.1"})
            if resp.status_code >= 400:
                raise FetchError(f"HTTP {resp.status_code} fetching {source}")
            return resp.text
        except httpx.HTTPError as e:
            raise FetchError(str(e)) from e
        finally:
            if owned:
                c.close()

    if not os.path.exists(source):
        raise FetchError(f"file not found: {source}")
    with open(source, "rb") as f:
        data = f.read()
    # Decode as UTF-8, falling back to latin-1 for pathological files.
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")
