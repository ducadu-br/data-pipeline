# data-pipeline

Ingestão e camada analítica **Saipos** + **iFood** → Neon (PostgreSQL), Lambdas na AWS `sa-east-1`.

| Lambda AWS | Ambiente | Papel |
|------------|----------|--------|
| `ingest-saipos` | prod | Vendas + caixas ([guidelines](guidelines/saipos-cashiers-api.md)) |
| `ingest_ifood` | prod | Financial, Review, Analytics (iFood) |
| `sheets-ingest` | prod | `dim_lojas` e cadastros (Google Sheets) |
| `ingest-saipos-dev` | dev | Mesmo código; Neon branch dev ([DUC-110](guidelines/duc-71-ingest-dev.md)) |
| `ingest_ifood-dev` | dev | Idem iFood → Neon dev |

**CI:** [test_saipos.yml](.github/workflows/test_saipos.yml) em push/PR quando `lambda/**` muda.

**CD:** [Deploy prod](.github/workflows/deploy_prod.yml) — merge em `main` com paths-filter (ou `workflow_dispatch` publica as três). [Deploy dev](.github/workflows/deploy_dev.yml) — manual (`ingest-*-dev`; escolha Saipos/iFood).

Schedulers EventBridge (AWS), todos às **6h** (America/Sao_Paulo), mesmo minuto: `ducadu-ingest-saipos-daily`, `ducadu-ingest-ifood-daily` (JSON em `schedule-saipos-daily.json`, `schedule-ifood-daily.json`). Caixas ao meio-dia: `ducadu-ingest-cashiers-daily` ([DUC-24.3](guidelines/duc-24-cashiers-schedule.md)). Legado desligado: `*-hourly`, `ducadu-ingest-daily` (`ingest_job`).

Neon (projeto `ducadu-saipos`): endpoints prod e dev com `suspend_timeout_seconds: 60` (corpo PATCH em `schedule-neon-suspend-60.json`).

Bootstrap dev (uma vez): `lambda/bootstrap_ingest_saipos_dev.ps1` e `bootstrap_ingest_ifood_dev.ps1`. Ver [guidelines/duc-71-ingest-dev.md](guidelines/duc-71-ingest-dev.md).

**CloudWatch (`ingest-saipos`):** a role `ingest_job-role-7r52zf43` usa a policy gerenciada versionada em `lambda/iam_ingest_lambda_execution_document.json`. Depois de renomear funções ou criar `*-dev`, aplicar com `lambda/attach_ingest_lambda_execution_policy.ps1` (incluir o ARN `log-group:/aws/lambda/<nome>` no JSON).

A pasta **`scripts/`** não é versionada — backfill e ingest pontual rodam só na máquina do operador.

App consumidor: [sistema-unico-ducadu](https://github.com/ducadu-br/sistema-unico-ducadu) (repo separado).