#!/usr/bin/env python3
"""GET api.saipos.com cashiers (se houver token) e valida contrato → Neon 025."""

from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

load_dotenv(ROOT.parent / ".env")

from src.config import STORE_SAIPOS_IDS, STORE_TOKENS, build_headers  # noqa: E402
from src.saipos_account import cashiers_parse as parse  # noqa: E402
from src.saipos_account.cashiers import probe_cashiers_auth  # noqa: E402
from src.saipos_account.schema import validate_cashiers_response  # noqa: E402
from src.utils.http import get_json  # noqa: E402


def main() -> int:
    probe = probe_cashiers_auth()
    print("probe:", json.dumps([{k: v for k, v in r.items() if k != "hint"} for r in probe]))

    store_key = next((k for k, t in STORE_TOKENS.items() if t), None)
    if not store_key:
        print("skip live GET: nenhum TOKEN_* no ambiente")
        return 0

    token = STORE_TOKENS[store_key]
    store_id = STORE_SAIPOS_IDS[store_key]
    today = date.today()
    ini = (today - timedelta(days=7)).isoformat()
    filt = parse.cashiers_filter(ini, today.isoformat())
    q = quote(json.dumps(filt, separators=(",", ":")), safe="")
    url = f"https://api.saipos.com/v1/stores/{store_id}/cashiers?filter={q}"

    try:
        data = get_json(url, headers=build_headers(token))
    except Exception as e:
        status = getattr(getattr(e, "response", None), "status_code", None)
        print(
            f"live GET failed: status={status} store={store_key} — "
            "tokens data.saipos.io não autorizam api.saipos.com"
        )
        return 1 if status in (401, 403) else 2

    errs = validate_cashiers_response(data)
    if errs:
        print("schema errors:", errs)
        return 3
    print(f"live GET ok: store={store_key} count={len(data)} schema=ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())