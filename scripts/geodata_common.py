#!/usr/bin/env python3
"""Shared helpers for reproducible ArcGIS geodata downloads."""
import http.client
import json
import re
import socket
import time
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

USER_AGENT = "SlepaMapa-geodata-builder/1.1"
DEFAULT_RETRIES = 6
DEFAULT_TIMEOUT = 120


def norm(value):
    """Normalize names for matching while ignoring diacritics and punctuation."""
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(char for char in value if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def request_json(url, params, retries=DEFAULT_RETRIES, timeout=DEFAULT_TIMEOUT):
    """Fetch one ArcGIS JSON page with bounded retries and a consistent user agent."""
    full_url = url + "?" + urlencode(params)
    request = Request(
        full_url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/geo+json, application/json",
        },
    )
    for attempt in range(retries):
        try:
            with urlopen(request, timeout=timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
            if data.get("error"):
                raise RuntimeError("ArcGIS error: " + json.dumps(data["error"], ensure_ascii=False))
            return data
        except (
            HTTPError,
            URLError,
            TimeoutError,
            socket.timeout,
            ConnectionError,
            http.client.IncompleteRead,
            http.client.RemoteDisconnected,
            json.JSONDecodeError,
            OSError,
        ) as error:
            if attempt == retries - 1:
                raise RuntimeError(
                    f"Download failed after {retries} attempts: {full_url}: {error}"
                ) from error
            delay = min(2 ** attempt, 20)
            print(
                f"  Retry {attempt + 1}/{retries - 1} in {delay}s: "
                f"{type(error).__name__}: {error}",
                flush=True,
            )
            time.sleep(delay)
