"""HTTP api.saipos.com — host fixo, sem redirect, retry 429/5xx."""

from __future__ import annotations

import random
import time
from typing import Any
from urllib.parse import urlparse

import requests

from src.config import DEFAULT_BACKOFF, DEFAULT_RETRIES, DEFAULT_TIMEOUT

_ALLOWED_HOSTS = frozenset({"api.saipos.com"})


def _check_url(url: str) -> None:
    host = urlparse(url).hostname
    if host not in _ALLOWED_HOSTS:
        raise ValueError(f"host not allowed for Saipos account API: {host!r}")


def get_json_account(
    url: str,
    *,
    headers: dict,
    timeout: int = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    backoff: int = DEFAULT_BACKOFF,
) -> Any:
    _check_url(url)
    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            r = requests.get(
                url,
                headers=headers,
                timeout=timeout,
                allow_redirects=False,
            )
            r.raise_for_status()
            return r.json()
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            last_exc = e
            if attempt >= retries:
                break
            time.sleep(backoff * attempt + random.uniform(0, 1))
        except requests.exceptions.HTTPError as e:
            status = e.response.status_code if e.response is not None else 0
            if status in (429, 502, 503, 504) and attempt < retries:
                last_exc = e
                time.sleep(backoff * attempt + random.uniform(0, 1))
                continue
            raise
    raise RuntimeError(f"GET account API failed after {retries} attempts: {last_exc}") from last_exc


def post_json_account(
    url: str,
    *,
    headers: dict,
    json_body: dict,
    timeout: int = DEFAULT_TIMEOUT,
) -> Any:
    _check_url(url)
    r = requests.post(
        url,
        json=json_body,
        headers=headers,
        timeout=timeout,
        allow_redirects=False,
    )
    r.raise_for_status()
    return r.json()