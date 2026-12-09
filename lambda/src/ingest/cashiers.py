"""Pull caixas api.saipos.com (conta). Upsert Neon = DUC-24.2."""

from __future__ import annotations

from datetime import date

from src.config import STORE_SAIPOS_IDS
from src.db import get_conn
from src.ingest.caixa_neon import upsert_caixa_pull
from src.saipos_account.auth import get_account_access_token, load_conta_credentials
from src.saipos_account.cashiers import CashiersPullResult, fetch_store_cashiers


def main(
    *,
    opened_from: date,
    opened_to: date,
    stores: list[str] | None = None,
) -> CashiersPullResult | None:
    email, pwd = load_conta_credentials()
    if not email or not pwd:
        print("[SKIP] cashiers: defina SAIPOS_CONTA_ID e SAIPOS_CONTA_PWD (ver guidelines/saipos-cashiers-api.md)")
        return None

    print("\n===== INGEST CASHIERS (conta Saipos) =====")
    get_account_access_token()
    store_filter = {s.lower() for s in stores} if stores else None

    merged = CashiersPullResult(caixas=[], movs=[], erros=[])
    for store_key in STORE_SAIPOS_IDS:
        if store_filter and store_key not in store_filter:
            print(f"[SKIP] cashiers loja '{store_key}' fora do filtro")
            continue
        print(f"--- cashiers {store_key.upper()} {opened_from} .. {opened_to} ---")
        part = fetch_store_cashiers(
            store_key,
            opened_from=opened_from,
            opened_to=opened_to,
            use_account_auth=True,
        )
        merged.caixas.extend(part.caixas)
        merged.movs.extend(part.movs)
        merged.erros.extend(part.erros)
        print(f"[CASHIERS] {store_key}: caixas={len(part.caixas)} movs={len(part.movs)} erros={len(part.erros)}")

    print(
        f"[CASHIERS-TOTAL] caixas={len(merged.caixas)} movs={len(merged.movs)} erros={len(merged.erros)}"
    )
    if merged.erros:
        print(f"[WARN] cashiers erros (amostra): {merged.erros[:5]}")
        print("[SKIP] cashiers neon upsert (pull com erros)")
        return merged

    if not merged.caixas:
        print("[CASHIERS-NEON] nada a gravar")
        return merged

    try:
        conn = get_conn()
        n_sess, n_mov = upsert_caixa_pull(conn, caixas=merged.caixas, movs=merged.movs)
        print(f"[CASHIERS-NEON] upsert ok sessoes={n_sess} movs={n_mov}")
    except Exception as e:
        merged.erros.append(["neon", str(e)[:120]])
        print(f"[ERROR] cashiers neon upsert: {e}")
    return merged