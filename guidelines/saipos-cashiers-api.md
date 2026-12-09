# API de caixas Saipos (`api.saipos.com`)

Usada pelo módulo **Frente de Caixa** (artifact) e pela ingest DUC-24. Distinta de `data.saipos.io` (vendas na Lambda hoje).

| Loja ingest | `id_store` | Token env |
|-------------|------------|-----------|
| barra | 11018 | `TOKEN_BARRA` |
| botafogo | 5378 | `TOKEN_BOTAFOGO` |
| tijuca | 48268 | `TOKEN_TIJUCA` |
| leblon | 89235 | `TOKEN_LEBLON` |

## Spike 24.0 — validar auth

**Lambda** (`ingest-saipos`, sem janela de datas):

```json
{"action": "probe_cashiers"}
```

**Local** (com tokens no ambiente):

```bash
cd lambda
python -c "import json; from src.saipos_account.cashiers import probe_cashiers_auth; print(json.dumps(probe_cashiers_auth(), indent=2))"
```

- **200** em todas as lojas com token → seguir 24.1 (Neon + ingest).
- **401/403** → tokens `data.saipos.io` **não** autorizam `api.saipos.com` (validado 2026-12-09 com `TOKEN_BOTAFOGO` / `TOKEN_LEBLON` → **403**). Pedir à TI credencial de conta (sessão `conta.saipos.com` / JWT LoopBack).

Validação de schema (fixture + GET quando houver token de conta):

```bash
cd lambda
pip install -r requirements.txt
python scripts/validate_cashiers_schema.py
pytest tests/ -q
```

Contrato API ↔ Neon: `lambda/src/saipos_account/schema.py` e migration `sql/025_app_caixa.sql` no repo sistema-unico-ducadu.

Código: `lambda/src/saipos_account/` (parse alinhado a `extrair_saipos.js` no repo sistema-unico-ducadu).