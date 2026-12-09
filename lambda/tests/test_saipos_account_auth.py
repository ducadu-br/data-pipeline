import os
from unittest.mock import MagicMock, patch

import pytest

from src.saipos_account.auth import (
    clear_account_token_cache,
    get_account_access_token,
    load_conta_credentials,
)


def test_load_conta_credentials_reads_env_after_set(monkeypatch):
    monkeypatch.delenv("SAIPOS_CONTA_ID", raising=False)
    monkeypatch.setenv("SAIPOS_CONTA_ID", "a@b.com")
    monkeypatch.setenv("SAIPOS_CONTA_PWD", "secret")
    assert load_conta_credentials() == ("a@b.com", "secret")


@patch("src.saipos_account.auth.post_json_account")
def test_token_cache_reuses_without_second_login(mock_post, monkeypatch):
    clear_account_token_cache()
    monkeypatch.setenv("SAIPOS_CONTA_ID", "a@b.com")
    monkeypatch.setenv("SAIPOS_CONTA_PWD", "pwd")
    mock_post.return_value = {"id": "tok123", "ttl": 3600, "userId": 1}

    t1 = get_account_access_token(force_refresh=True)
    t2 = get_account_access_token()
    assert t1 == t2 == "tok123"
    assert mock_post.call_count == 1
    body = mock_post.call_args.kwargs["json_body"]
    assert body.get("force") is True


@patch("src.saipos_account.auth.post_json_account")
def test_login_error_no_response_body_in_message(mock_post, monkeypatch):
    clear_account_token_cache()
    monkeypatch.setenv("SAIPOS_CONTA_ID", "a@b.com")
    monkeypatch.setenv("SAIPOS_CONTA_PWD", "pwd")
    mock_post.side_effect = RuntimeError("Login Saipos conta falhou (HTTP 401)")
    with pytest.raises(RuntimeError, match="HTTP 401"):
        get_account_access_token(force_refresh=True)