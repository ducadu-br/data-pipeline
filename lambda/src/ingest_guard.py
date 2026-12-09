"""Garante que ingest de dev não grave no Neon de produção (DUC-71)."""

from __future__ import annotations

import os

PROD_NEON_MARKER = "ep-ancient-haze-acllxf1k"


def validate_neon_target() -> None:
    """Chamar no início do handler de ingest."""
    url = (os.getenv("DATABASE_URL") or "").strip()
    if not url:
        return
    amb = (os.getenv("INGEST_AMBIENTE") or "prod").strip().lower()
    if amb == "dev" and PROD_NEON_MARKER in url:
        raise RuntimeError(
            "INGEST_AMBIENTE=dev mas DATABASE_URL aponta para o Neon de produção. "
            "Use bootstrap_ingest_saipos_dev.ps1."
        )