# DUC-24 — melhorias de segurança (branch cashiers)

Relatório completo: [avaliacao-seguranca.md](avaliacao-seguranca.md) (R9, R18).

## Implementado nesta PR

| Item | Correção |
|------|----------|
| R9 job horário | `include_cashiers` **default false**; ativar com `"include_cashiers": true` no evento até upsert Neon (24.2) |
| R9 `force` | Login com cache por `ttl` (folga 120s); `force: true` só na renovação |
| R9 loader | `load_conta_credentials()` usa `os.getenv` em tempo de chamada (após `load_saipos_env()`) |
| R9 probe | `probe_report_ok` exige **4 lojas**; resposta sem campo `hint` |
| R18 paginação | `limit`/`skip` 100; falha se schema inválido em qualquer página |
| R18 schema | Valida **todos** os registros antes do parse |
| R18 HTTP | `get_json_account` / `post_json_account`: host `api.saipos.com`, `allow_redirects=False` |
| R18 fixture | `cashier_api_sample.json` sintético (sem nomes reais) |
| R18 dinheiro | `Decimal` no parse |
| R18 sessão | `SaiposAccountSession` sem payload `raw` do login |
| CI | `test_saipos.yml` com `permissions: contents: read` |

## Pendente (fora do escopo desta PR / pós-upsert)

- Upsert Neon com transação, `competencia` SP, `Decimal` no banco (R9 desenho).
- Secrets Manager em vez de env plain na Lambda (R11).
- Conta técnica dedicada (operacional / DUC-90).