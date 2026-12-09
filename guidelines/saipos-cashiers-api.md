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
- **TOKEN_*** (`data.saipos.io`) → **403** em `api.saipos.com`.
- **Conta Saipos** (usuário do PDV): `POST https://api.saipos.com/v1/users/login` com `email`, `password`, **`force: true`** (derruba sessão “já logado” do browser) e headers `Origin: https://conta.saipos.com`. Resposta `id` = access token (~15 dias `ttl`).
- GET cashiers: header **`Authorization: <id>`** (sem `Bearer`) + mesmos headers de browser. Um login lê as 4 lojas.
- Local/Lambda: `SAIPOS_CONTA_ID` + `SAIPOS_CONTA_PWD` (Secrets Manager em prod; **não** commitar). Script: `python probe_saipos_conta_login.py`.

Validação de schema (fixture + GET quando houver token de conta):

```bash
cd lambda
pip install -r requirements.txt
python validate_cashiers_schema.py
pytest tests/ -q
```

Contrato API ↔ Neon: `lambda/src/saipos_account/schema.py` e migration `sql/025_app_caixa.sql` no repo sistema-unico-ducadu.

Código: `lambda/src/saipos_account/` (parse alinhado a `extrair_saipos.js` no repo sistema-unico-ducadu).