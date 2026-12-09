"""Transformação api.saipos.com cashiers → linhas do artifact (extrair_saipos.js)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

_SP_TZ = timezone(timedelta(hours=-3))


def fmt_saipos_local(iso: str | None) -> str:
    if not iso:
        return ""
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    local = dt.astimezone(_SP_TZ)
    return local.strftime("%Y-%m-%d %H:%M")


def cashiers_filter(
    opened_from: str,
    opened_to: str,
    *,
    limit: int | None = None,
    skip: int | None = None,
) -> dict:
    """opened_from / opened_to: YYYY-MM-DD (competência/janela em São Paulo)."""
    filt: dict = {
        "include": [
            "user",
            "cashier_pay_types",
            {
                "relation": "cashiers_transactions",
                "scope": {"where": {"id_sale": None}},
            },
        ],
        "order": "opened_at asc",
        "where": {
            "opened_at": {
                "between": [
                    f"{opened_from}T00:00:00-03:00",
                    f"{opened_to}T23:59:59-03:00",
                ]
            }
        },
    }
    if limit is not None:
        filt["limit"] = limit
    if skip is not None:
        filt["skip"] = skip
    return filt


def fin_transactions_filter(ids: list[int]) -> dict:
    return {"where": {"id_store_fin_transaction": {"inq": ids}}}


def fin_transactions_with_category_filter(ids: list[int]) -> dict:
    return {
        "where": {"id_store_fin_transaction": {"inq": ids}},
        "include": ["category_financial"],
    }


def parse_cashier_row(c: dict, loja: str, cats: dict[int, str]) -> tuple[list, list]:
    """Retorna (linha_caixa, linhas_mov) no formato array do artifact."""
    tx = sorted(
        c.get("cashiers_transactions") or [],
        key=lambda t: t.get("created_at") or "",
    )
    cash_type = (tx[0] or {}).get("id_store_payment_type") if tx else None
    ab = next(
        (
            t
            for t in tx
            if t.get("created_at") == c.get("opened_at")
            and not t.get("id_store_fin_transaction")
        ),
        None,
    )
    if ab is None:
        ab = next(
            (
                t
                for t in tx
                if not t.get("id_store_fin_transaction") and not t.get("id_store_cash_transac_transfer")
            ),
            None,
        )
    oth = [t for t in tx if t is not ab]
    ret = sum(
        (
            Decimal(str(t.get("transaction_value") or 0))
            for t in oth
            if Decimal(str(t.get("transaction_value") or 0)) < 0
        ),
        Decimal(0),
    )
    ref = sum(
        (
            Decimal(str(t.get("transaction_value") or 0))
            for t in oth
            if Decimal(str(t.get("transaction_value") or 0)) > 0
        ),
        Decimal(0),
    )
    pt = next(
        (p for p in (c.get("cashier_pay_types") or []) if p.get("id_store_payment_type") == cash_type),
        {},
    )
    abv = ab.get("transaction_value") if ab else None
    vend = None
    if pt.get("expected_value") is not None and abv is not None:
        vend = float(
            Decimal(str(pt["expected_value"]))
            - Decimal(str(abv))
            - ret
            - ref
        )
        vend = round(vend, 2)

    user = c.get("user") or {}
    usuario = user.get("full_name") or user.get("first_name") or ""

    caixa_line = [
        str(c["id_store_cashier"]),
        loja,
        fmt_saipos_local(c.get("opened_at")),
        fmt_saipos_local(c.get("closed_at")),
        abv,
        vend,
        float(ret.quantize(Decimal("0.01"))),
        float(ref.quantize(Decimal("0.01"))),
        pt.get("cash_value"),
        (c.get("open_notes") or "").strip(),
        (c.get("close_notes") or "").strip(),
        (c.get("notes_revision") or "").strip(),
        usuario,
    ]

    mov_lines: list[list] = []
    for t in oth:
        val = round(float(t.get("transaction_value") or 0), 2)
        if t.get("id_store_cash_transac_transfer"):
            tipo = "Transferência (saída)" if val < 0 else "Transferência (entrada)"
        else:
            tipo = "Retirada" if val < 0 else "Reforço"
        fin_id = t.get("id_store_fin_transaction")
        cat = ""
        if fin_id is not None:
            cat = cats.get(int(fin_id), "")
        mov_lines.append(
            [
                str(t["id_store_cashier_transaction"]),
                str(c["id_store_cashier"]),
                loja,
                fmt_saipos_local(t.get("created_at")),
                val,
                tipo,
                (t.get("notes") or "").strip(),
                cat,
            ]
        )

    return caixa_line, mov_lines


def fin_categories_from_batches(
    rel_rows: list[dict],
    cat_rows: list[dict],
    fin_ids: list[int],
) -> dict[int, str]:
    rel: dict[int, int | None] = {}
    for f in rel_rows:
        rel[f["id_store_fin_transaction"]] = f.get("id_store_fin_trans_relation")

    cat_by_fin: dict[int, str] = {}
    for f in cat_rows:
        cf = f.get("category_financial") or {}
        cat_by_fin[f["id_store_fin_transaction"]] = cf.get("desc_store_category_financial") or ""

    out: dict[int, str] = {}
    for fid in fin_ids:
        rid = rel.get(fid)
        out[fid] = cat_by_fin.get(rid, "") if rid else ""
    return out