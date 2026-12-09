from unittest.mock import MagicMock, patch

import pytest
import requests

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
    assert "force" not in body


def _http_error(status: int, payload: dict) -> requests.HTTPError:
    resp = MagicMock()
    resp.status_code = status
    resp.json.return_value = payload
    exc = requests.HTTPError(response=resp)
    return exc


@patch("src.saipos_account.auth.post_json_account")
def test_login_force_only_when_session_already_open(mock_post, monkeypatch):
    clear_account_token_cache()
    monkeypatch.setenv("SAIPOS_CONTA_ID", "a@b.com")
    monkeypatch.setenv("SAIPOS_CONTA_PWD", "pwd")
    mock_post.side_effect = [
        _http_error(401, {"error": {"code": "LOGIN_FAILED_ALREADY_LOGGED_IN"}}),
        {"id": "tok456", "ttl": 3600},
    ]

    token = get_account_access_token(force_refresh=True)
    assert token == "tok456"
    assert mock_post.call_count == 2
    assert "force" not in mock_post.call_args_list[0].kwargs["json_body"]
    assert mock_post.call_args_list[1].kwargs["json_body"].get("force") is True


@patch("src.saipos_account.auth.post_json_account")
def test_login_error_no_response_body_in_message(mock_post, monkeypatch):
    clear_account_token_cache()
    monkeypatch.setenv("SAIPOS_CONTA_ID", "a@b.com")
    monkeypatch.setenv("SAIPOS_CONTA_PWD", "pwd")
    mock_post.side_effect = _http_error(401, {"error": {"code": "LOGIN_FAILED"}})
    with pytest.raises(RuntimeError, match="HTTP 401"):
        get_account_access_token(force_refresh=True)