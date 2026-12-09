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
- **401/403** → tokens `data.saipos.io` não servem para `api.saipos.com`; pedir à TI credencial de conta ou cookie/API key documentada.

Código: `lambda/src/saipos_account/` (parse alinhado a `extrair_saipos.js` no repo sistema-unico-ducadu).