"""GET cashiers em api.saipos.com (DUC-24)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from datetime import date, timedelta
from urllib.parse import quote

import requests

from src.config import API_SAIPOS_ACCOUNT, STORE_SAIPOS_IDS, STORE_TOKENS, build_headers
from src.saipos_account import cashiers_parse as parse
from src.saipos_account.auth import (
    account_api_headers,
    get_account_access_token,
    get_json_account_authed,
    load_conta_credentials,
)
from src.utils.http import get_json as get_json_data_api
from src.saipos_account.schema import validate_cashiers_response

_CHUNK = 100
_PAGE_SIZE = 100
_MAX_CASHIER_PAGES = 50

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


def probe_report_ok(report: list[dict], *, expected_stores: int = 4) -> bool:
    tested = [r for r in report if r.get("error") != "no_token"]
    if len(tested) < expected_stores:
        return False
    if not tested:
        return False
    return all(r.get("ok") for r in tested)


def public_probe_report(report: list[dict]) -> list[dict]:
    """Remove corpo upstream (hint) das respostas expostas."""
    return [{k: v for k, v in r.items() if k != "hint"} for r in report]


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


def _fetch_cashiers_page(
    store_id: int,
    opened_from: str,
    opened_to: str,
    *,
    use_account_auth: bool,
    headers: dict | None = None,
) -> list[dict]:
    out: list[dict] = []
    skip = 0
    prev_first_id: int | None = None
    page = 0
    while True:
        page += 1
        if page > _MAX_CASHIER_PAGES:
            raise RuntimeError(f"cashiers pagination exceeded {_MAX_CASHIER_PAGES} pages")
        filt = parse.cashiers_filter(opened_from, opened_to, limit=_PAGE_SIZE, skip=skip)
        url = _filter_url(store_id, "cashiers", filt)
        if use_account_auth:
            data = get_json_account_authed(url)
        else:
            data = get_json_data_api(url, headers=headers or {})
        if not isinstance(data, list):
            raise RuntimeError("cashiers response is not a list")
        errs = validate_cashiers_response(data)
        if errs:
            raise RuntimeError(f"cashiers schema invalid: {errs[:3]}")
        if data:
            first_id = data[0].get("id_store_cashier")
            if skip > 0 and first_id is not None and first_id == prev_first_id:
                raise RuntimeError("cashiers pagination stuck (skip ignored by API)")
            prev_first_id = first_id
        out.extend(data)
        if len(data) < _PAGE_SIZE:
            break
        skip += _PAGE_SIZE
    return out


def _account_get_json(url: str, *, use_account_auth: bool, headers: dict | None) -> Any:
    if use_account_auth:
        return get_json_account_authed(url)
    return get_json_data_api(url, headers=headers or {})


def _fetch_fin_categories(
    store_id: int,
    fin_ids: list[int],
    *,
    use_account_auth: bool,
    headers: dict | None = None,
) -> dict[int, str]:
    if not fin_ids:
        return {}
    fin_ids = sorted(set(fin_ids))
    rel_rows: list[dict] = []
    cat_rows: list[dict] = []
    for i in range(0, len(fin_ids), _CHUNK):
        ch = fin_ids[i : i + _CHUNK]
        url = _filter_url(store_id, "store_fin_transactions", parse.fin_transactions_filter(ch))
        rel_rows.extend(_account_get_json(url, use_account_auth=use_account_auth, headers=headers) or [])

    rel_ids = {r.get("id_store_fin_trans_relation") for r in rel_rows if r.get("id_store_fin_trans_relation")}
    rids = sorted(rel_ids)
    for i in range(0, len(rids), _CHUNK):
        ch = rids[i : i + _CHUNK]
        url = _filter_url(
            store_id,
            "store_fin_transactions",
            parse.fin_transactions_with_category_filter(ch),
        )
        cat_rows.extend(_account_get_json(url, use_account_auth=use_account_auth, headers=headers) or [])

    return parse.fin_categories_from_batches(rel_rows, cat_rows, fin_ids)


def fetch_store_cashiers(
    store_key: str,
    *,
    opened_from: date,
    opened_to: date,
    headers: dict | None = None,
    use_account_auth: bool = True,
) -> CashiersPullResult:
    store_id = STORE_SAIPOS_IDS[store_key]
    loja = _STORE_LABEL[store_key]
    caixas: list[list] = []
    movs: list[list] = []
    erros: list[list] = []

    for a, b in _month_ranges(opened_from, opened_to):
        try:
            data = _fetch_cashiers_page(
                store_id, a, b, use_account_auth=use_account_auth, headers=headers
            )
        except requests.HTTPError as e:
            erros.append([loja, a, e.response.status_code if e.response is not None else "http"])
            continue
        except Exception as e:
            erros.append([loja, a, str(e)[:40]])
            continue

        fin_ids: list[int] = []
        for c in data:
            for t in c.get("cashiers_transactions") or []:
                fid = t.get("id_store_fin_transaction")
                if fid is not None:
                    fin_ids.append(int(fid))

        try:
            cats = _fetch_fin_categories(
                store_id, fin_ids, use_account_auth=use_account_auth, headers=headers
            )
        except Exception as e:
            erros.append([loja, a, f"categorias {e}"])
            cats = {}

        for c in data:
            line, mlines = parse.parse_cashier_row(c, loja, cats)
            caixas.append(line)
            movs.extend(mlines)

    return CashiersPullResult(caixas=caixas, movs=movs, erros=erros)


def _account_mode() -> bool:
    email, pwd = load_conta_credentials()
    return bool(email and pwd)


def probe_cashiers_auth(stores: dict[str, str | None] | None = None) -> list[dict]:
    """Spike: GET mínima por loja (mês corrente)."""
    use_account = stores is None and _account_mode()
    if use_account:
        try:
            token = get_account_access_token()
        except ValueError:
            token = None
        pairs = {k: token for k in STORE_TOKENS} if token else dict(STORE_TOKENS)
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
            if use_account:
                data = get_json_account_authed(url)
            else:
                from src.utils.http import get_json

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
            print(f"[PROBE-CASHIERS] {store_key} HTTP {status}")
            results.append(
                {
                    "store": store_key,
                    "store_id": store_id,
                    "ok": False,
                    "status": status,
                    "count": 0,
                }
            )
        except Exception as e:
            results.append({"store": store_key, "store_id": store_id, "ok": False, "error": str(e)})

    return results