from datetime import date
from unittest.mock import MagicMock, patch

from src.ingest.cashiers import main
from src.saipos_account.cashiers import CashiersPullResult


@patch("src.ingest.cashiers.get_conn")
@patch("src.ingest.cashiers.fetch_store_cashiers")
@patch("src.ingest.cashiers.get_account_access_token")
@patch("src.ingest.cashiers.load_conta_credentials")
def test_neon_upsert_skipped_when_pull_has_erros(
    mock_creds, mock_token, mock_fetch, mock_get_conn, monkeypatch,
):
    monkeypatch.setenv("SAIPOS_CONTA_ID", "a@b.com")
    monkeypatch.setenv("SAIPOS_CONTA_PWD", "x")
    mock_creds.return_value = ("a@b.com", "x")
    mock_fetch.return_value = CashiersPullResult(
        caixas=[["1"]],
        movs=[],
        erros=[["BARRA", "2025-01", "http"]],
    )

    result = main(opened_from=date(2025, 1, 1), opened_to=date(2025, 1, 31))
    assert result is not None
    assert result.erros
    mock_get_conn.assert_not_called()