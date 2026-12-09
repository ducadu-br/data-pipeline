import time
import random
from typing import Any

import requests

from src.config import DEFAULT_BACKOFF, DEFAULT_RETRIES, DEFAULT_TIMEOUT


def get_json(url: str, *, headers: dict, timeout: int = DEFAULT_TIMEOUT) -> Any:
    last_exc: Exception | None = None
    for attempt in range(1, DEFAULT_RETRIES + 1):
        try:
            r = requests.get(url, headers=headers, timeout=timeout)
            r.raise_for_status()
            return r.json()
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            last_exc = e
            if attempt >= DEFAULT_RETRIES:
                break
            wait = DEFAULT_BACKOFF * attempt + random.uniform(0, 1)
            print(f"[RETRY] GET {url[:80]}… attempt={attempt} wait={wait:.1f}s — {type(e).__name__}")
            time.sleep(wait)
        except requests.exceptions.HTTPError as e:
            status = e.response.status_code if e.response is not None else 0
            if status in (429, 502, 503, 504) and attempt < DEFAULT_RETRIES:
                wait = DEFAULT_BACKOFF * attempt + random.uniform(0, 1)
                print(f"[RETRY] GET HTTP {status} attempt={attempt} wait={wait:.1f}s")
                time.sleep(wait)
                continue
            raise
    raise RuntimeError(f"GET failed after {DEFAULT_RETRIES} attempts: {last_exc}") from last_exc