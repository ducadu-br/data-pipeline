# data-pipeline

Ingestão e camada analítica **Saipos** + **iFood** → Neon (PostgreSQL), Lambdas na AWS `sa-east-1`.

| Lambda AWS | Workflow GHA | Papel |
|------------|--------------|--------|
| `ingest-saipos` | [deploy_saipos.yml](.github/workflows/deploy_saipos.yml) | Vendas (`data.saipos.io`) + caixas (`api.saipos.com`, `SAIPOS_CONTA_*`, [guidelines](guidelines/saipos-cashiers-api.md)) |
| `ingest_ifood` | [deploy_ifood.yml](.github/workflows/deploy_ifood.yml) | Financial, Review, Analytics (iFood) |
| `sheets-ingest` | [deploy_sheets.yml](.github/workflows/deploy_sheets.yml) | `dim_lojas` e cadastros (Google Sheets) |

**CI:** [test_saipos.yml](.github/workflows/test_saipos.yml) roda em push (qualquer branch) e em PR quando `lambda/**` muda.

**CD:** merge em `main` dispara deploy só da(s) Lambda(s) cujos paths mudaram (`workflow_dispatch` continua disponível). Sheets/ifood não disparam por mudanças genéricas em `utils/` (ex.: só Saipos); mudar só `.github/workflows/deploy_*.yml` não republica código.

Schedulers EventBridge (AWS): `ducadu-ingest-saipos-hourly`, `ducadu-ingest-ifood-hourly`, `ducadu-ingest-cashiers-daily` ([DUC-24.3](guidelines/duc-24-cashiers-schedule.md)).

**Dev (DUC-110):** `ingest-saipos-dev` e `ingest_ifood-dev` gravam no Neon de dev — [guidelines/duc-71-ingest-dev.md](guidelines/duc-71-ingest-dev.md). Deploy: **Deploy Saipos/iFood Lambda (dev)** (`workflow_dispatch`).

A pasta **`scripts/`** não é versionada — backfill e ingest pontual rodam só na máquina do operador.

App consumidor: [sistema-unico-ducadu](https://github.com/ducadu-br/sistema-unico-ducadu) (repo separado).