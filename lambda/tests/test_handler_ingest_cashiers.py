from __future__ import annotations

from unittest.mock import MagicMock, patch

import lambda_function


def test_ingest_cashiers_erros_metric_and_retry() -> None:
    result = MagicMock()
    result.erros = [["barra", "timeout"]]
    result.caixas = []
    result.movs = []
    ctx = MagicMock(invoked_function_arn="arn:aws:lambda:sa-east-1:123:function:ingest-saipos")
    with (
        patch("src.ingest.cashiers.main", return_value=result),
        patch.object(lambda_function, "_emit_cashiers_error_metric") as metric,
        patch.object(lambda_function, "_schedule_retry") as retry,
    ):
        out = lambda_function.lambda_handler({"action": "ingest_cashiers", "lookback_days": 8}, ctx)
    assert out["statusCode"] == 502
    metric.assert_called_once_with(1)
    retry.assert_called_once_with({"action": "ingest_cashiers", "lookback_days": 8}, ctx.invoked_function_arn)


def test_ingest_cashiers_ok_skips_metric() -> None:
    result = MagicMock()
    result.erros = []
    result.caixas = [1]
    result.movs = []
    with (
        patch("src.ingest.cashiers.main", return_value=result),
        patch.object(lambda_function, "_emit_cashiers_error_metric") as metric,
    ):
        out = lambda_function.lambda_handler({"action": "ingest_cashiers"}, None)
    assert out["statusCode"] == 200
    metric.assert_not_called()