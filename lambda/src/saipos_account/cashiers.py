"""GET cashiers em api.saipos.com (DUC-24)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, timedelta
from urllib.parse import quote

import requests

from src.config import API_SAIPOS_ACCOUNT, STORE_SAIPOS_IDS, STORE_TOKENS, build_headers
from src.saipos_account.auth import account_api_headers, load_conta_credentials, login_account
from src.saipos_account import cashiers_parse as parse
from src.utils.http import get_json

_CHUNK = 100

_STORE_LABEL = {
    "barra": "BARRA",
    "botafogo": "BOTAFOGO",
    "tijuca": "TIJUCA",
    "leblon": "LEBLON",
}


@dataclass
class CashiersPullResult:
    caixas: list[list]
    movs: list[list]
    erros: list[list]


def probe_report_ok(report: list[dict]) -> bool:
    tested = [r for r in report if r.get("error") != "no_token"]
    if not tested:
        return False
    return all(r.get("ok") for r in tested)


def _filter_url(store_id: int, resource: str, filter_obj: dict) -> str:
    q = quote(json.dumps(filter_obj, separators=(",", ":")), safe="")
    return f"{API_SAIPOS_ACCOUNT}/stores/{store_id}/{resource}?filter={q}"


def _month_ranges(ini: date, fim: date) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    y, m = ini.year, ini.month
    while (y, m) <= (fim.year, fim.month):
        first = date(y, m, 1)
        if m == 12:
            last_day = date(y, 12, 31)
        else:
            last_day = date(y, m + 1, 1) - timedelta(days=1)
        a = max(ini, first).isoformat()
        b = min(fim, last_day).isoformat()
        out.append((a, b))
        m += 1
        if m > 12:
            m = 1
            y += 1
    return out


def _fetch_fin_categories(store_id: int, headers: dict, fin_ids: list[int]) -> dict[int, str]:
    if not fin_ids:
        return {}
    fin_ids = sorted(set(fin_ids))
    rel_rows: list[dict] = []
    cat_rows: list[dict] = []
    for i in range(0, len(fin_ids), _CHUNK):
        ch = fin_ids[i : i + _CHUNK]
        url = _filter_url(store_id, "store_fin_transactions", parse.fin_transactions_filter(ch))
        rel_rows.extend(get_json(url, headers=headers) or [])

    rel_ids = {r.get("id_store_fin_trans_relation") for r in rel_rows if r.get("id_store_fin_trans_relation")}
    rids = sorted(rel_ids)
    for i in range(0, len(rids), _CHUNK):
        ch = rids[i : i + _CHUNK]
        url = _filter_url(
            store_id,
            "store_fin_transactions",
            parse.fin_transactions_with_category_filter(ch),
        )
        cat_rows.extend(get_json(url, headers=headers) or [])

    return parse.fin_categories_from_batches(rel_rows, cat_rows, fin_ids)


def fetch_store_cashiers(
    store_key: str,
    token: str,
    *,
    opened_from: date,
    opened_to: date,
) -> CashiersPullResult:
    store_id = STORE_SAIPOS_IDS[store_key]
    loja = _STORE_LABEL[store_key]
    headers = build_headers(token)
    caixas: list[list] = []
    movs: list[list] = []
    erros: list[list] = []

    for a, b in _month_ranges(opened_from, opened_to):
        url = _filter_url(store_id, "cashiers", parse.cashiers_filter(a, b))
        try:
            data = get_json(url, headers=headers)
        except requests.HTTPError as e:
            erros.append([loja, a, e.response.status_code if e.response is not None else "http"])
            continue
        except Exception as e:
            erros.append([loja, a, str(e)[:40]])
            continue

        fin_ids: list[int] = []
        for c in data or []:
            for t in c.get("cashiers_transactions") or []:
                fid = t.get("id_store_fin_transaction")
                if fid is not None:
                    fin_ids.append(int(fid))

        try:
            cats = _fetch_fin_categories(store_id, headers, fin_ids)
        except Exception as e:
            erros.append([loja, a, f"categorias {e}"])
            cats = {}

        for c in data or []:
            line, mlines = parse.parse_cashier_row(c, loja, cats)
            caixas.append(line)
            movs.extend(mlines)

    return CashiersPullResult(caixas=caixas, movs=movs, erros=erros)


def _resolve_account_token() -> str | None:
    email, pwd = load_conta_credentials()
    if not email or not pwd:
        return None
    return login_account(email=email, password=pwd).token


def probe_cashiers_auth(stores: dict[str, str | None] | None = None) -> list[dict]:
    """Spike 24.0: GET mínima por loja (mês corrente)."""
    account_token = _resolve_account_token() if stores is None else None
    use_account = account_token is not None
    if use_account:
        pairs = {k: account_token for k in STORE_TOKENS}
    else:
        pairs = stores if stores is not None else STORE_TOKENS
    today = date.today()
    ini = today.replace(day=1).isoformat()
    filt = parse.cashiers_filter(ini, today.isoformat())
    q = quote(json.dumps(filt, separators=(",", ":")), safe="")
    results: list[dict] = []

    for store_key, token in pairs.items():
        store_id = STORE_SAIPOS_IDS.get(store_key)
        if not store_id:
            results.append({"store": store_key, "ok": False, "error": "unknown_store"})
            continue
        if not token:
            results.append({"store": store_key, "store_id": store_id, "ok": False, "error": "no_token"})
            continue
        url = f"{API_SAIPOS_ACCOUNT}/stores/{store_id}/cashiers?filter={q}"
        headers = account_api_headers(token) if use_account else build_headers(token)
        try:
            data = get_json(url, headers=headers)
            results.append(
                {
                    "store": store_key,
                    "store_id": store_id,
                    "ok": True,
                    "status": 200,
                    "count": len(data) if isinstance(data, list) else 0,
                }
            )
        except requests.HTTPError as e:
            status = e.response.status_code if e.response is not None else 0
            preview = (e.response.text or "")[:120] if e.response is not None else None
            results.append(
                {
                    "store": store_key,
                    "store_id": store_id,
                    "ok": False,
                    "status": status,
                    "count": 0,
                    "hint": preview,
                }
            )
        except Exception as e:
            results.append({"store": store_key, "store_id": store_id, "ok": False, "error": str(e)})

    return results