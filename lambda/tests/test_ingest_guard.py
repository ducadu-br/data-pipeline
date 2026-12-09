from __future__ import annotations

import os
from unittest.mock import patch

import pytest

from src.ingest_guard import validate_neon_target


def test_dev_refuses_prod_url() -> None:
    with patch.dict(
        os.environ,
        {"INGEST_AMBIENTE": "dev", "DATABASE_URL": "postgresql://u:p@ep-ancient-haze-acllxf1k-pooler.neon.tech/db"},
        clear=False,
    ):
        with pytest.raises(RuntimeError, match="produção"):
            validate_neon_target()


def test_dev_allows_dev_url() -> None:
    with patch.dict(
        os.environ,
        {"INGEST_AMBIENTE": "dev", "DATABASE_URL": "postgresql://u:p@ep-other-branch.neon.tech/db"},
        clear=False,
    ):
        validate_neon_target()