from unittest.mock import patch

import pytest

from src.saipos_account.cashiers import _MAX_CASHIER_PAGES, _fetch_cashiers_page


def _cashier_row(cid: int) -> dict:
    return {
        "id_store_cashier": cid,
        "opened_at": "2099-01-01T00:00:00.000Z",
        "closed_at": "2099-01-01T23:00:00.000Z",
        "open_notes": "",
        "close_notes": "",
        "notes_revision": "",
        "user": {"full_name": "X"},
        "cashier_pay_types": [],
        "cashiers_transactions": [],
    }


@patch("src.saipos_account.cashiers.get_json_account_authed")
def test_pagination_stops_at_max_pages(mock_get):
    n = {"page": 0}

    def next_page(*_args, **_kwargs):
        n["page"] += 1
        return [_cashier_row(n["page"]) for _ in range(100)]

    mock_get.side_effect = next_page
    with pytest.raises(RuntimeError, match=str(_MAX_CASHIER_PAGES)):
        _fetch_cashiers_page(1, "2099-01-01", "2099-01-31", use_account_auth=True)
    assert mock_get.call_count == _MAX_CASHIER_PAGES


@patch("src.saipos_account.cashiers.get_json_account_authed")
def test_pagination_stuck_when_skip_ignored(mock_get):
    page = [_cashier_row(42) for _ in range(100)]

    def always_same(*_args, **_kwargs):
        return page

    mock_get.side_effect = always_same
    with pytest.raises(RuntimeError, match="stuck"):
        _fetch_cashiers_page(1, "2099-01-01", "2099-01-31", use_account_auth=True)