import pytest

from src.saipos_account.http_account import get_json_account


def test_rejects_foreign_host():
    with pytest.raises(ValueError, match="host not allowed"):
        get_json_account("https://evil.example/cashiers", headers={})