"""Upsert app.caixa_* a partir das linhas do parse (DUC-24.2)."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from psycopg import Connection

_SP = ZoneInfo("America/Sao_Paulo")

UPSERT_CAIXA_SESSAO_SQL = """
INSERT INTO app.caixa_sessao (
    id_store_cashier,
    loja,
    opened_at,
    closed_at,
    abertura_val,
    vendas_dinheiro,
    retiradas,
    reforcos,
    fechamento_contado,
    open_notes,
    close_notes,
    notes_revision,
    usuario,
    competencia
)
VALUES (
    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
)
ON CONFLICT (id_store_cashier) DO UPDATE SET
    loja               = EXCLUDED.loja,
    opened_at          = EXCLUDED.opened_at,
    closed_at          = EXCLUDED.closed_at,
    abertura_val       = EXCLUDED.abertura_val,
    vendas_dinheiro    = EXCLUDED.vendas_dinheiro,
    retiradas          = EXCLUDED.retiradas,
    reforcos           = EXCLUDED.reforcos,
    fechamento_contado = EXCLUDED.fechamento_contado,
    open_notes         = EXCLUDED.open_notes,
    close_notes        = EXCLUDED.close_notes,
    notes_revision     = EXCLUDED.notes_revision,
    usuario            = EXCLUDED.usuario,
    competencia        = EXCLUDED.competencia,
    ingestido_em       = now()
"""

UPSERT_CAIXA_MOV_SQL = """
INSERT INTO app.caixa_movimento (
    id_store_cashier_transaction,
    id_store_cashier,
    loja,
    movimento_em,
    valor,
    tipo,
    motivo,
    categoria_saipos
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (id_store_cashier_transaction) DO UPDATE SET
    id_store_cashier  = EXCLUDED.id_store_cashier,
    loja              = EXCLUDED.loja,
    movimento_em      = EXCLUDED.movimento_em,
    valor             = EXCLUDED.valor,
    tipo              = EXCLUDED.tipo,
    motivo            = EXCLUDED.motivo,
    categoria_saipos  = EXCLUDED.categoria_saipos,
    ingestido_em      = now()
"""


def _local_fmt_to_timestamptz(s: str) -> datetime | None:
    if not (s or "").strip():
        return None
    naive = datetime.strptime(s.strip(), "%Y-%m-%d %H:%M")
    return naive.replace(tzinfo=_SP).astimezone(timezone.utc)


def competencia_from_opened_local(opened_local: str) -> date:
    if not (opened_local or "").strip():
        raise ValueError("opened_at vazio para competencia")
    return datetime.strptime(opened_local.strip()[:10], "%Y-%m-%d").date()


def sessao_row_from_parse(line: list[Any]) -> tuple:
    """line = saída parse_cashier_row (13 colunas antes de competencia)."""
    opened_local = line[2]
    return (
        int(line[0]),
        line[1],
        _local_fmt_to_timestamptz(opened_local),
        _local_fmt_to_timestamptz(line[3]),
        line[4],
        line[5],
        line[6],
        line[7],
        line[8],
        line[9] or "",
        line[10] or "",
        line[11] or "",
        line[12] or "",
        competencia_from_opened_local(opened_local),
    )


def mov_row_from_parse(mov: list[Any]) -> tuple:
    return (
        int(mov[0]),
        int(mov[1]),
        mov[2],
        _local_fmt_to_timestamptz(mov[3]),
        mov[4],
        mov[5],
        mov[6] or "",
        mov[7] or "",
    )


def upsert_caixa_pull(conn: Connection, *, caixas: list[list], movs: list[list]) -> tuple[int, int]:
    sessoes = [sessao_row_from_parse(c) for c in caixas]
    mov_rows = [mov_row_from_parse(m) for m in movs]
    with conn.transaction():
        with conn.cursor() as cur:
            if sessoes:
                cur.executemany(UPSERT_CAIXA_SESSAO_SQL, sessoes)
            if mov_rows:
                cur.executemany(UPSERT_CAIXA_MOV_SQL, mov_rows)
    return len(sessoes), len(mov_rows)