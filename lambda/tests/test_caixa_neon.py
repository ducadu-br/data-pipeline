from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from src.ingest.caixa_neon import competencia_from_opened_local, mov_row_from_parse, sessao_row_from_parse

_SP = ZoneInfo("America/Sao_Paulo")


def test_sessao_row_maps_timestamps_and_competencia():
    line = [
        "9900001",
        "BARRA",
        "2025-06-01 18:30",
        "2025-06-02 03:13",
        200.0,
        70.0,
        -30.0,
        10.0,
        100.0,
        "ab",
        "fe",
        "",
        "Maria",
    ]
    row = sessao_row_from_parse(line)
    assert row[0] == 9900001
    assert row[1] == "BARRA"
    assert row[13] == date(2025, 6, 1)
    opened = row[2]
    assert opened == datetime(2025, 6, 1, 18, 30, tzinfo=_SP).astimezone(timezone.utc)


def test_mov_row_from_parse():
    mov = ["880002", "9900001", "BARRA", "2025-06-01 20:00", -50.0, "Retirada", "compra", "Outros"]
    row = mov_row_from_parse(mov)
    assert row[0] == 880002
    assert row[4] == -50.0
    assert row[5] == "Retirada"


def test_competencia_from_opened_local():
    assert competencia_from_opened_local("2099-01-15 12:00") == date(2099, 1, 15)