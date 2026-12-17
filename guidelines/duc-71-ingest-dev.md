# DUC-71 — ingestão de dados só no Neon de dev

## Problema

O **Sistema Único dev** (`ducadu-sistema-app-dev` + branch Neon **dev**) já está isolado de produção (SharePoint `_AMBIENTE_DEV`, usuários seed, etc.). As Lambdas **data-pipeline** (`ingest-saipos`, `ingest_ifood`, `sheets-ingest`) gravavam apenas em `DATABASE_URL` de **produção**. Views como `app.v_vendas_itens_dia` e tabelas `app.caixa_*` no staging ficavam vazias até copiar amostras à mão.

## Solução (fase 1 — Saipos e iFood)

### Saipos

| Peça | Produção | Dev |
|------|----------|-----|
| Lambda | `ingest-saipos` | **`ingest-saipos-dev`** |
| `DATABASE_URL` | Neon prod | Connection string do **branch dev** |
| `INGEST_AMBIENTE` | `prod` (default) | **`dev`** |
| EventBridge | horário + caixas diário | **nenhum** (invoke manual) |
| APIs externas | Saipos / conta | **mesmas credenciais** (somente leitura; escrita só no Neon dev) |

Guarda no código: `validate_neon_target()` recusa `INGEST_AMBIENTE=dev` com endpoint `ep-ancient-haze-acllxf1k`.

### Bootstrap (uma vez)

```powershell
cd data-pipeline/lambda
# DATABASE_URL_DEV em ../.env.dev ou ../../sistema-unico-ducadu/.env.dev
.\bootstrap_ingest_saipos_dev.ps1
```

**Schema `public` no Neon dev:** o branch dev só tinha `app.*` até espelhar as tabelas Saipos/iFood de prod. Rode uma vez (amostra de dados, mesma contagem de tabelas que prod):

```powershell
cd sistema-unico-ducadu
uv run python scripts/mirror_neon_dev_public_from_prod.py
uv run python scripts/apply_app_sql.py --dev
```

Ver `sistema-unico-ducadu/scripts/README-migrations.md` (seção espelho `public.*`).

### Deploy de código na dev

Actions → **Deploy dev** (`workflow_dispatch`, branch = código a publicar) — job `ingest-saipos-dev` sem tocar produção.

### Smoke no staging

Depois de migrations `019`/`020`/`025` no Neon dev, **dois** invokes (vendas + caixas). Salve os JSON localmente (gitignored), ex. `invoke-sales-dev-smoke.json` / `invoke-cashiers-dev-smoke.json`.

**Vendas** (`ingest_job.main` — sales, items, status histories):

```json
{"incremental": false, "start_date": "2026-12-13", "end_date": "2026-12-13", "stores": ["botafogo"]}
```

```bash
aws lambda invoke --region sa-east-1 --function-name ingest-saipos-dev \
  --cli-read-timeout 300 --payload file://invoke-sales-dev-smoke.json out-sales.json
```

**Caixas**:

```json
{"action": "ingest_cashiers", "lookback_days": 3}
```

```bash
aws lambda invoke --region sa-east-1 --function-name ingest-saipos-dev \
  --cli-read-timeout 300 --payload file://invoke-cashiers-dev-smoke.json out-cashiers.json
```

Conferir Neon dev (`public.sales` no dia do smoke, `app.caixa_sessao`) e telas no staging.

### iFood

| Peça | Produção | Dev |
|------|----------|-----|
| Lambda | `ingest_ifood` | **`ingest_ifood-dev`** |
| `DATABASE_URL` / `INGEST_AMBIENTE` | prod | branch dev + `dev` |
| EventBridge | `ducadu-ingest-ifood-daily` (prod; dev sem scheduler) | **nenhum** |
| OAuth iFood | apps de produção | **mesmas credenciais** (gravação só no Neon dev) |

```powershell
cd data-pipeline/lambda
.\bootstrap_ingest_ifood_dev.ps1
```

Deploy: Actions → **Deploy dev** (checkbox iFood).

Smoke (janela curta):

```json
{"lookback_days": 2, "incremental": false}
```

```bash
aws lambda invoke --region sa-east-1 --function-name ingest_ifood-dev \
  --cli-read-timeout 300 --payload file://payload.json out.json
```

## Fase 2 (backlog DUC-110)

- `sheets-ingest-dev` ou escopo reduzido de sync no dev
- Secret `DATABASE_URL_DEV` no repo **data-pipeline** para o workflow de deploy dev
- Opcional: scheduler **desligado** que só existe em prod (já garantido por função separada)

## Ver também

- [sistema-unico-ducadu/docs/duc-71-integracoes-pipeline-dev.md](https://github.com/ducadu-br/sistema-unico-ducadu/blob/main/docs/duc-71-integracoes-pipeline-dev.md)
- `lambda/README.md` (ambiente dev) no sistema-unico