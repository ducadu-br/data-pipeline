#!/usr/bin/env python3
"""Spike: login conta + probe cashiers. Uso local — SAIPOS_CONTA_ID / SAIPOS_CONTA_PWD."""

from __future__ import annotations

import json
import sys
from datetime import date
from urllib.parse import quote

from src.config import STORE_SAIPOS_IDS, STORE_TOKENS
from src.saipos_account.auth import account_api_headers
from src.saipos_account import cashiers_parse as parse
from src.saipos_account.auth import load_conta_credentials, login_account
from src.saipos_account.cashiers import probe_cashiers_auth, probe_report_ok
from src.saipos_account.env_load import load_saipos_env
from src.saipos_account.schema import validate_cashiers_response
from src.utils.http import get_json


def main() -> int:
    load_saipos_env()
    email, password = load_conta_credentials()
    if not email or not password:
        print("Faltam SAIPOS_CONTA_ID e SAIPOS_CONTA_PWD em env.txt/.env (salve o arquivo no disco).")
        return 2

    sess = login_account(email=email, password=password)
    print("login_ok:", sess.login_url, "user_id=", sess.user_id)

    today = date.today()
    ini = today.replace(day=1).isoformat()
    filt = parse.cashiers_filter(ini, today.isoformat())
    q = quote(json.dumps(filt, separators=(",", ":")), safe="")
    store_id = STORE_SAIPOS_IDS["botafogo"]
    url = f"https://api.saipos.com/v1/stores/{store_id}/cashiers?filter={q}"

    data = get_json(url, headers=sess.headers())
    errs = validate_cashiers_response(data)
    print("cashiers_botafogo count=", len(data) if isinstance(data, list) else type(data))
    if errs:
        print("schema_errors", errs[:5])
        return 3
    print("schema_ok")

    report = probe_cashiers_auth()
    safe = [{k: v for k, v in r.items() if k != "hint"} for r in report]
    print("probe_all:", json.dumps(safe))
    ok = probe_report_ok(report)
    print("probe_ok_all:", ok)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())