"""Login conta Saipos (api.saipos.com) — spike; não é a API data.saipos.io."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any

import requests

from src.config import API_SAIPOS_ACCOUNT, DEFAULT_TIMEOUT

LOGIN_URL = f"{API_SAIPOS_ACCOUNT}/users/login"

_BROWSER_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Origin": "https://conta.saipos.com",
    "Referer": "https://conta.saipos.com/",
}


@dataclass
class SaiposAccountSession:
    token: str
    user_id: str | None
    raw: dict[str, Any]
    login_url: str

    def headers(self) -> dict[str, str]:
        raw = self.token.replace("Bearer ", "", 1).strip() if self.token.lower().startswith("bearer") else self.token
        return {**_BROWSER_HEADERS, "Authorization": raw}


def account_api_headers(access_token: str) -> dict[str, str]:
    """Headers para GET api.saipos.com (não usar Bearer — LoopBack da conta)."""
    raw = access_token.replace("Bearer ", "", 1).strip() if access_token.lower().startswith("bearer") else access_token
    return {**_BROWSER_HEADERS, "Authorization": raw}


def _parse_login_response(data: Any, login_url: str) -> SaiposAccountSession | None:
    if not isinstance(data, dict):
        return None
    token = data.get("id") or data.get("token") or data.get("accessToken")
    if not token:
        return None
    if not str(token).lower().startswith("bearer"):
        token = str(token)
    uid = data.get("userId") or data.get("user_id")
    if uid is None and isinstance(data.get("user"), dict):
        uid = data["user"].get("id")
    return SaiposAccountSession(token=token, user_id=str(uid) if uid is not None else None, raw=data, login_url=login_url)


def login_account(*, email: str, password: str, timeout: int = DEFAULT_TIMEOUT) -> SaiposAccountSession:
    """POST /v1/users/login (LoopBack). WAF exige Origin; sessão ativa exige force=true."""
    body = {"email": email, "password": password, "force": True}
    try:
        r = requests.post(LOGIN_URL, json=body, headers=_BROWSER_HEADERS, timeout=timeout)
    except requests.RequestException as e:
        raise RuntimeError(f"Login Saipos conta falhou: {type(e).__name__}: {e}") from e
    if r.status_code not in (200, 201):
        snippet = (r.text or "")[:200].replace("\n", " ")
        raise RuntimeError(f"Login Saipos conta HTTP {r.status_code}: {snippet}")
    data = r.json()
    sess = _parse_login_response(data, LOGIN_URL)
    if not sess:
        raise RuntimeError(f"Login OK mas sem token id na resposta keys={list(data.keys())}")
    return sess


def load_conta_credentials() -> tuple[str, str]:
    from src.config import SAIPOS_CONTA_ID, SAIPOS_CONTA_PWD

    email = SAIPOS_CONTA_ID or os.getenv("SAIPOS_CONTA_EMAIL") or ""
    password = SAIPOS_CONTA_PWD or os.getenv("SAIPOS_CONTA_PASSWORD") or ""
    return email.strip(), password.strip()