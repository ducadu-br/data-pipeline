"""Login conta Saipos (api.saipos.com) — cache por ttl; force só se sessão ocupada."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any

import requests

from src.config import API_SAIPOS_ACCOUNT, DEFAULT_TIMEOUT
from src.saipos_account.http_account import get_json_account, post_json_account

LOGIN_URL = f"{API_SAIPOS_ACCOUNT}/users/login"
_ALREADY_LOGGED = "LOGIN_FAILED_ALREADY_LOGGED_IN"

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

_REFRESH_BUFFER_SEC = 120
_CACHE: dict[str, Any] = {"token": None, "expires_at": 0.0, "user_id": None}


@dataclass
class SaiposAccountSession:
    token: str
    user_id: str | None
    login_url: str = LOGIN_URL

    def headers(self) -> dict[str, str]:
        return account_api_headers(self.token)


def account_api_headers(access_token: str) -> dict[str, str]:
    raw = access_token.replace("Bearer ", "", 1).strip() if access_token.lower().startswith("bearer") else access_token
    return {**_BROWSER_HEADERS, "Authorization": raw}


def load_conta_credentials() -> tuple[str, str]:
    email = (os.getenv("SAIPOS_CONTA_ID") or os.getenv("SAIPOS_CONTA_EMAIL") or "").strip()
    password = (os.getenv("SAIPOS_CONTA_PWD") or os.getenv("SAIPOS_CONTA_PASSWORD") or "").strip()
    return email, password


def clear_account_token_cache() -> None:
    _CACHE.update(token=None, expires_at=0.0, user_id=None)


def _login_error_code(exc: requests.HTTPError) -> str | None:
    if exc.response is None:
        return None
    try:
        payload = exc.response.json()
    except json.JSONDecodeError:
        return None
    err = payload.get("error") if isinstance(payload, dict) else None
    if isinstance(err, dict):
        return err.get("code")
    return None


def _login_request(*, force: bool) -> dict[str, Any]:
    email, password = load_conta_credentials()
    body: dict[str, Any] = {"email": email, "password": password}
    if force:
        body["force"] = True
    try:
        return post_json_account(LOGIN_URL, headers=_BROWSER_HEADERS, json_body=body, timeout=DEFAULT_TIMEOUT)
    except requests.HTTPError as exc:
        if not force and _login_error_code(exc) == _ALREADY_LOGGED:
            return _login_request(force=True)
        status = exc.response.status_code if exc.response is not None else None
        raise RuntimeError(f"Login Saipos conta falhou (HTTP {status})") from exc


def _store_token_from_login(data: dict[str, Any]) -> str:
    token = data.get("id") or data.get("token") or data.get("accessToken")
    if not token:
        raise RuntimeError("Login Saipos sem access token na resposta")
    token = str(token)
    now = time.time()
    ttl = int(data.get("ttl") or 3600)
    uid = data.get("userId") or data.get("user_id")
    if uid is None and isinstance(data.get("user"), dict):
        uid = data["user"].get("id_user") or data["user"].get("id")
    _CACHE["token"] = token
    _CACHE["expires_at"] = now + ttl
    _CACHE["user_id"] = str(uid) if uid is not None else None
    return token


def get_account_access_token(*, force_refresh: bool = False) -> str:
    """Cache no processo (container Lambda). Tenta login sem force antes de derrubar sessão."""
    email, password = load_conta_credentials()
    if not email or not password:
        raise ValueError("SAIPOS_CONTA_ID e SAIPOS_CONTA_PWD são obrigatórios")

    now = time.time()
    cached = _CACHE.get("token")
    expires_at = float(_CACHE.get("expires_at") or 0)
    if cached and not force_refresh and now < expires_at - _REFRESH_BUFFER_SEC:
        return str(cached)

    if force_refresh:
        clear_account_token_cache()

    data = _login_request(force=False)
    return _store_token_from_login(data)


def get_json_account_authed(url: str, *, allow_retry: bool = True) -> Any:
    """GET com token em cache; em 401 limpa cache e renova uma vez."""
    headers = account_api_headers(get_account_access_token())
    try:
        return get_json_account(url, headers=headers)
    except requests.HTTPError as exc:
        if allow_retry and exc.response is not None and exc.response.status_code == 401:
            clear_account_token_cache()
            headers = account_api_headers(get_account_access_token(force_refresh=True))
            return get_json_account(url, headers=headers)
        raise


def account_session() -> SaiposAccountSession:
    token = get_account_access_token()
    return SaiposAccountSession(token=token, user_id=_CACHE.get("user_id"))