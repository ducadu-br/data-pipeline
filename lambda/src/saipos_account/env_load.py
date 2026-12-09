"""Carrega SAIPOS_* de .env / env.txt (repo data-pipeline) sem imprimir segredos."""

from __future__ import annotations

import os
from pathlib import Path


def _parse_file(path: Path) -> None:
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if "=" not in s:
            continue
        key, _, val = s.partition("=")
        key = key.strip()
        if not key.startswith("SAIPOS_"):
            continue
        os.environ.setdefault(key, val.strip())


def load_saipos_env() -> None:
    root = Path(__file__).resolve().parents[3]  # data-pipeline/
    _parse_file(root / "env.txt")
    _parse_file(root / ".env")
    try:
        from dotenv import load_dotenv

        load_dotenv(root / ".env")
    except ImportError:
        pass