"""Contrato parse → schema → SQL upsert (evita drift com migration 025 / Neon)."""

import json
import re
from pathlib import Path

from src.ingest.caixa_neon import (
    UPSERT_CAIXA_MOV_SQL,
    UPSERT_CAIXA_SESSAO_SQL,
    mov_row_from_parse,
    sessao_row_from_parse,
)
from src.saipos_account.cashiers_parse import parse_cashier_row
from src.saipos_account.schema import NEON_CAIXA_MOV_COLUMNS, NEON_CAIXA_SESSAO_COLUMNS

FIXTURE = Path(__file__).parent / "fixtures" / "cashier_api_sample.json"

_INSERT_COLS_RE = re.compile(r"INSERT INTO app\.caixa_\w+ \((.*?)\)\s*VALUES", re.DOTALL)


def _insert_columns(sql: str) -> list[str]:
    m = _INSERT_COLS_RE.search(sql)
    assert m, "INSERT INTO app.caixa_* não encontrado no SQL de upsert"
    return [c.strip() for c in m.group(1).replace("\n", " ").split(",") if c.strip()]


def test_parse_row_width_matches_schema_minus_competencia():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    line, movs = parse_cashier_row(data[0], "BARRA", {770001: "Outros"})
    assert len(line) == len(NEON_CAIXA_SESSAO_COLUMNS) - 1
    assert movs and len(movs[0]) == len(NEON_CAIXA_MOV_COLUMNS)


def test_upsert_sql_columns_match_schema():
    sess_cols = _insert_columns(UPSERT_CAIXA_SESSAO_SQL)
    mov_cols = _insert_columns(UPSERT_CAIXA_MOV_SQL)
    assert sess_cols == NEON_CAIXA_SESSAO_COLUMNS
    assert mov_cols == NEON_CAIXA_MOV_COLUMNS


def test_row_tuples_match_sql_placeholder_count():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    line, movs = parse_cashier_row(data[0], "BARRA", {770001: "Outros"})
    sess_row = sessao_row_from_parse(line)
    mov_row = mov_row_from_parse(movs[0])
    values_sess = UPSERT_CAIXA_SESSAO_SQL.split("VALUES", 1)[1].split("ON CONFLICT", 1)[0]
    values_mov = UPSERT_CAIXA_MOV_SQL.split("VALUES", 1)[1].split("ON CONFLICT", 1)[0]
    assert values_sess.count("%s") == len(sess_row) == len(NEON_CAIXA_SESSAO_COLUMNS)
    assert values_mov.count("%s") == len(mov_row) == len(NEON_CAIXA_MOV_COLUMNS)