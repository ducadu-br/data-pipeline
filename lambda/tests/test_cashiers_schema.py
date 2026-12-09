import json
from pathlib import Path

from src.saipos_account.cashiers_parse import parse_cashier_row
from src.saipos_account.schema import NEON_CAIXA_MOV_COLUMNS, NEON_CAIXA_SESSAO_COLUMNS, validate_cashiers_response

FIXTURE = Path(__file__).parent / "fixtures" / "cashier_api_sample.json"


def test_fixture_matches_api_contract():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert validate_cashiers_response(data) == []


def test_parse_populates_neon_column_shapes():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    line, movs = parse_cashier_row(data[0], "BARRA", {770001: "Outros"})
    assert len(line) == len(NEON_CAIXA_SESSAO_COLUMNS) - 1
    assert line[0] == "9900001"
    assert line[1] == "BARRA"
    assert movs and len(movs[0]) == len(NEON_CAIXA_MOV_COLUMNS)