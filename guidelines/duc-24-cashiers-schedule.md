# DUC-24.3 — agenda diária de caixas

Após migration `025` no Neon e deploy com upsert (24.2), ativar o scheduler dedicado (não misturar com vendas horárias — R9).

## EventBridge Scheduler

Arquivo de referência: [`schedule-cashiers-daily.json`](../schedule-cashiers-daily.json).

```bash
aws scheduler create-schedule --cli-input-json file://schedule-cashiers-daily.json
# ou update-schedule se o nome já existir
```

Payload: `{"action":"ingest_cashiers","lookback_days":8}` — equivalente ao invoke manual documentado em [saipos-cashiers-api.md](saipos-cashiers-api.md).

## Falha parcial (`erros[]`)

A Lambda responde **502** no corpo quando o pull tem erros; o runtime da Lambda ainda conta como execução **bem-sucedida**. Por isso:

1. O handler publica métrica customizada `Ducadu/IngestSaipos` → `CashiersIngestErrors` (valor = quantidade de erros).
2. Em falha, agenda **retry** em 60 min (mesmo mecanismo das vendas), preservando `action` e `lookback_days`.

### Alarme CloudWatch (console ou IaC)

| Campo | Valor |
|-------|--------|
| Métrica | `CashiersIngestErrors`, namespace `Ducadu/IngestSaipos` |
| Estatística | Sum |
| Período | 5 min |
| Limiar | ≥ 1 |
| Ação | SNS/e-mail do time (mesmo canal dos ingest existentes) |

Opcional: alarme separado em `Errors` da função `ingest-saipos` para exceções não tratadas.

## Checklist pós-merge

- [ ] `SAIPOS_CONTA_ID` / `SAIPOS_CONTA_PWD` e `DATABASE_URL` na Lambda `ingest-saipos`
- [ ] Migration `025` aplicada no Neon de produção
- [x] Scheduler `ducadu-ingest-cashiers-daily` ENABLED
- [ ] Alarme `CashiersIngestErrors` ativo (IAM `cloudwatch:PutMetricData` na role ingest — já havia AccessDenied no smoke)
- [ ] Smoke: invoke manual `ingest_cashiers` e conferir linhas em `app.caixa_sessao`