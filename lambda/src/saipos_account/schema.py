"""Contrato LoopBack cashiers → colunas Neon (app.caixa_*)."""

from __future__ import annotations

from typing import Any

# Campos usados pelo parse (extrair_saipos.js) e pela migration 025 no sud.
CASHIER_REQUIRED = frozenset(
    {"id_store_cashier", "opened_at", "cashiers_transactions", "cashier_pay_types"}
)
CASHIER_OPTIONAL = frozenset(
    {"closed_at", "open_notes", "close_notes", "notes_revision", "user"}
)
TX_REQUIRED = frozenset(
    {"id_store_cashier_transaction", "created_at", "transaction_value"}
)
TX_OPTIONAL = frozenset(
    {
        "id_store_fin_transaction",
        "id_store_cash_transac_transfer",
        "id_store_payment_type",
        "id_sale",
        "notes",
    }
)
PAY_REQUIRED = frozenset({"id_store_payment_type", "cash_value", "expected_value"})

NEON_CAIXA_SESSAO_COLUMNS = [
    "id_store_cashier",
    "loja",
    "opened_at",
    "closed_at",
    "abertura_val",
    "vendas_dinheiro",
    "retiradas",
    "reforcos",
    "fechamento_contado",
    "open_notes",
    "close_notes",
    "notes_revision",
    "usuario",
    "competencia",
]

NEON_CAIXA_MOV_COLUMNS = [
    "id_store_cashier_transaction",
    "id_store_cashier",
    "loja",
    "movimento_em",
    "valor",
    "tipo",
    "motivo",
    "categoria_saipos",
]


def _missing(obj: dict, required: frozenset[str]) -> list[str]:
    return sorted(k for k in required if k not in obj)


def validate_cashier_api_record(c: dict[str, Any]) -> list[str]:
    """Lista erros vazia = OK para ingest."""
    errs: list[str] = []
    if not isinstance(c, dict):
        return ["cashier:not_object"]
    errs.extend(f"cashier:missing_{k}" for k in _missing(c, CASHIER_REQUIRED))
    for i, t in enumerate(c.get("cashiers_transactions") or []):
        if not isinstance(t, dict):
            errs.append(f"tx[{i}]:not_object")
            continue
        errs.extend(f"tx[{i}]:missing_{k}" for k in _missing(t, TX_REQUIRED))
    for i, p in enumerate(c.get("cashier_pay_types") or []):
        if not isinstance(p, dict):
            errs.append(f"pay[{i}]:not_object")
            continue
        errs.extend(f"pay[{i}]:missing_{k}" for k in _missing(p, PAY_REQUIRED))
    if c.get("user") is not None and not isinstance(c.get("user"), dict):
        errs.append("user:not_object")
    return errs


def validate_cashiers_response(data: Any) -> list[str]:
    if not isinstance(data, list):
        return ["response:not_array"]
    errs: list[str] = []
    for i, c in enumerate(data[:5]):
        for e in validate_cashier_api_record(c):
            errs.append(f"[{i}]{e}")
    return errs