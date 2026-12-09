#!/usr/bin/env python3
"""GET api.saipos.com cashiers e valida contrato → Neon 025."""

from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from urllib.parse import quote

from src.config import STORE_SAIPOS_IDS, STORE_TOKENS
from src.saipos_account import cashiers_parse as parse
from src.saipos_account.auth import account_api_headers, account_session, load_conta_credentials
from src.saipos_account.http_account import get_json_account
from src.saipos_account.cashiers import probe_cashiers_auth, probe_report_ok
from src.saipos_account.env_load import load_saipos_env
from src.saipos_account.schema import validate_cashiers_response
from src.config import build_headers
from src.utils.http import get_json


def main() -> int:
    load_saipos_env()
    report = probe_cashiers_auth()
    print("probe:", json.dumps([{k: v for k, v in r.items() if k != "hint"} for r in report]))
    if probe_report_ok(report):
        print("probe_ok (conta ou tokens válidos)")
        return 0

    email, pwd = load_conta_credentials()
    store_key = next((k for k, t in STORE_TOKENS.items() if t), None)
    if email and pwd:
        sess = account_session()
        headers = sess.headers()
        store_id = STORE_SAIPOS_IDS["botafogo"]
    elif store_key:
        token = STORE_TOKENS[store_key] or ""
        headers = build_headers(token)
        store_id = STORE_SAIPOS_IDS[store_key]
    else:
        print("skip live GET: defina SAIPOS_CONTA_* ou TOKEN_*")
        return 2

    today = date.today()
    ini = (today - timedelta(days=7)).isoformat()
    filt = parse.cashiers_filter(ini, today.isoformat())
    q = quote(json.dumps(filt, separators=(",", ":")), safe="")
    url = f"https://api.saipos.com/v1/stores/{store_id}/cashiers?filter={q}"

    try:
        if email and pwd:
            data = get_json_account(url, headers=headers)
        else:
            data = get_json(url, headers=headers)
    except Exception as e:
        status = getattr(getattr(e, "response", None), "status_code", None)
        print(f"live GET failed: status={status}")
        return 1 if status in (401, 403) else 2

    errs = validate_cashiers_response(data)
    if errs:
        print("schema errors:", errs)
        return 3
    print(f"live GET ok: count={len(data)} schema=ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())