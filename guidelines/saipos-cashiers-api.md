# API de caixas Saipos (`api.saipos.com`)

Usada pelo módulo **Frente de Caixa** (DUC-24) e pelo robô Claude. Distinta de `data.saipos.io` (vendas, `TOKEN_*`).

| Loja | `id_store` | Vendas (`data.saipos.io`) |
|------|------------|---------------------------|
| barra | 11018 | `TOKEN_BARRA` |
| botafogo | 5378 | `TOKEN_BOTAFOGO` |
| tijuca | 48268 | `TOKEN_TIJUCA` |
| leblon | 89235 | `TOKEN_LEBLON` |

## Onde moram as credenciais (DUC-90)

| Ambiente | Variáveis | Onde configurar |
|----------|-----------|-----------------|
| **Local** | `SAIPOS_CONTA_ID`, `SAIPOS_CONTA_PWD` | `data-pipeline/env.txt` ou `.env` (ambos no `.gitignore`). **Nunca commitar.** |
| **AWS Lambda `ingest-saipos`** | Mesmos nomes | Console AWS → Lambda → Configuration → Environment variables, ou `aws lambda update-function-configuration`. Criptografia em repouso pela AWS; restringir IAM `lambda:GetFunctionConfiguration`. |
| **Recomendado (próximo passo ops)** | Igual | [Secrets Manager](https://docs.aws.amazon.com/secretsmanager/) `ducadu/saipos-conta` (JSON `id`/`pwd`) + leitura no cold start — ainda não automatizado no deploy; hoje é env direto na função. |

Conta **técnica** (não pessoal do Gabriel): login `force: true` invalida outras sessões do mesmo usuário.

Não reutilizar `TOKEN_*` para caixas (403).

## Auth conta

- `POST https://api.saipos.com/v1/users/login` — body `{ "email", "password", "force": true }`, headers `Origin`/`Referer` `https://conta.saipos.com`.
- GET cashiers: `Authorization: <id>` **sem** `Bearer`.

Código: `lambda/src/saipos_account/auth.py`.

## Lambda — ações

```json
{"action": "probe_cashiers"}
```

```json
{"action": "ingest_cashiers", "lookback_days": 8}
```

Ingest horária de vendas: manter `include_cashiers` **`false`** (R9). Caixas no horário próprio: scheduler `ducadu-ingest-cashiers-daily` ou invoke `ingest_cashiers` — ver [duc-24-cashiers-schedule.md](duc-24-cashiers-schedule.md). Login em cache pelo `ttl`; `force` só na renovação. Ver [duc-24-avaliacao-seguranca.md](duc-24-avaliacao-seguranca.md).

`ingest_cashiers` faz pull + upsert em `app.caixa_sessao` / `app.caixa_movimento` (`lambda/src/ingest/caixa_neon.py`) após migration `025` no Neon. Sem upsert se o pull tiver `erros[]`. Requer `DATABASE_URL` na Lambda ([DUC-24](https://linear.app/ducadu/issue/DUC-24)).

## Local

```bash
cd lambda
python probe_saipos_conta_login.py
python validate_cashiers_schema.py
pytest tests/ -q
```

Schema: `lambda/src/saipos_account/schema.py` · Neon: `sql/025_app_caixa.sql` (repo sistema-unico-ducadu).

PR data-pipeline: https://github.com/ducadu-br/data-pipeline/pull/1