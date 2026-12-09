# Avaliação de segurança e qualidade — repositório `data-pipeline`

Data: 2026-12-09  
Código lido: branch `feat/duc-24-cashiers-spike` @ `21d9f49`, que contém `main` mais o spike de caixas. O relatório cobre o repositório, não só o diff.  
Fora de escopo (não dá para afirmar daqui): resource policy das Lambdas, se a Function URL de `sheets-ingest` está pública, policy do bucket `ducadu-landing`, escopo real das access keys do GitHub, e se `sql/008` já rodou no Neon.

Três funções empacotam o mesmo `lambda/src`: `ingest-saipos`, `ingest_ifood`, `sheets-ingest`. As três abrem o Neon pelo túnel `cloudflared` e gravam no bucket `ducadu-landing`.

## Resumo

O padrão de SQL está parametrizado (`%s` / `executemany`). O que falta é controle em volta desse caminho: autenticação que abre se o segredo não existe, erro de ingestão iFood engolido com HTTP 200, download de URL que vem no JSON, `TRUNCATE` commitado antes da carga, credencial de dono do banco em arquivo local, e binário de túnel baixado de `releases/latest`.

Teste automatizado existe só para o parse de caixas. Vendas, iFood, Sheets, túnel e HTTP não têm suíte.

Ação imediata, antes do resto: rotacionar a senha do role `neondb_owner`. Ela está em claro em `.mcp.json` na raiz do repo. O arquivo **não** está no git (`*.json` no `.gitignore`; `git ls-files` e `git log` não têm esse path). O cliente MCP usa o role dono, que lê CPF, financeiro e consegue DDL. Trocar por um role só de leitura do que o editor precisa, e manter o arquivo fora do git.

## Achados

| ID | Sev. | Onde | Achado |
|----|------|------|--------|
| R1 | Alta | `.mcp.json` | URI do `neondb_owner` em claro no working tree |
| R2 | Alta | `lambda_sheets_function.py` | Function URL segue sem token se `SHEETS_SYNC_TOKEN` estiver vazio |
| R3 | Alta | `ingest/ifood.py`, `lambda_ifood_function.py` | Falha por dia/merchant é engolida; a Lambda responde 200 |
| R4 | Alta | `ifood.py` reconciliação, `ifood/client.py` | `merchants` do evento não é allowlist; GET cego da URL do JSON |
| R5 | Alta | `ingest/sheets.py` | `TRUNCATE` já commitado quando o `INSERT` falha |
| R6 | Alta | `ingest/sales_items.py` | `_SUCCESS` é gravado antes do upsert de choices |
| R7 | Alta | três workflows de deploy, `db.py` | `cloudflared` de `releases/latest`; segredo do Access no argv |
| R8 | Alta | vendas, iFood, S3 | CPF, endereço, NFCe, review e JSON cru sem cifra, retenção ou role próprio no código |
| R9 | Alta | spike de caixas | Login `force: true` no job horário, sem gravar o pull |
| R10 | Média | três handlers | Evento inteiro no log; `str(e)` no body (DSN, corpo OAuth, trecho de JSON) |
| R11 | Média | `config.py`, Sheets, iFood | Segredos em variável de ambiente, com fallback de credencial iFood |
| R12 | Média | `.github/workflows/deploy_*.yml` | `workflow_dispatch` publica a branch escolhida com access key estática |
| R13 | Média | handlers e params | Janela calculada em UTC e enviada sem offset |
| R14 | Média | `ingest/sales.py` | `DELETE` de pagamentos e `INSERT` em commits separados |
| R15 | Média | `requirements.txt` | `requests==2.31.0`; `boto3` sem pin |
| R16 | Média | S3 + Sheets | Dois invokes ao mesmo tempo apagam prefixo ou dimensão |
| R17 | Média | `sql/` | `003` recria tabela de senha; views sem `GRANT` mínimo |
| R18 | Média | caixas | Paginação, schema, loader de `env.txt`, fixture real, probe parcial |
| R19 | Baixa | status histories, client iFood, empacote | Coluna de data solta, fila de eventos morta, `src/` inteiro nas três funções |

### R1 — Senha de dono do Neon no working tree

`.mcp.json` aponta o MCP de Postgres para o role `neondb_owner` no pooler (o mesmo endpoint que o comentário de `lambda/src/db.py` usa de exemplo), com `sslmode=require`. Não está versionado. Continua sendo a credencial mais forte do sistema, em arquivo, no mesmo diretório que o git.

**Correção:** rotacionar a senha no Neon agora. Criar um role de leitura para o MCP. Colocar `.mcp.json` no `.gitignore` pelo nome, não só via `*.json`, para um `git add -f` acidental ficar óbvio no review. Não colar essa URI em issue, log ou fixture.

### R2 — Sheets: autenticação que não falha fechada

`lambda_sheets_function.py` só recusa a chamada quando o evento tem `requestContext` **e** `SHEETS_SYNC_TOKEN` está definido **e** o header não bate. Token vazio: a Function URL executa o sync. Invoke direto (console, EventBridge, `lambda:InvokeFunction`) não tem `requestContext` e também entra. O sync faz `TRUNCATE` de `dim_lojas`, `dim_produtos` e `ficha_tecnica` e usa a service account do Google.

A comparação do header é `!=`, não `hmac.compare_digest`.

**Correção:** se `requestContext` existe, recusar quando o token falta ou não confere. Function URL com auth `AWS_IAM`, não `NONE`. Invoke direto continua dependendo só do IAM: restringir o principal. Não devolver `str(e)` nesse handler (o `JSONDecodeError` do `json.loads` da service account inclui um pedaço do documento, onde está a private key).

### R3 — iFood reporta sucesso quando o dia falhou

`_ingest_step` captura qualquer exceção, imprime e devolve 0. `main` soma zeros e termina normal. `lambda_ifood_function.py` responde 200 `"iFood ingestion completed"`. O retry do EventBridge Scheduler só arma no `except` de fora, então falha de API, OAuth ou banco **não** reagenda. O log tem o erro; o schedule e quem invocou não têm.

**Correção:** acumular falhas e, se a lista não estiver vazia, levantar no fim do `main` (500, com retry). Diferenciar “dia sem dado” de “dia que estourou”. Não marcar `_SUCCESS` nesse caso (hoje o marker fica dentro da função, depois do upsert; manter essa ordem e não marcar se o passo seguinte ainda pode falhar — ver R6).

### R4 — Merchant do evento e download da reconciliação

`main` usa `merchants` do evento quando a lista vem preenchida. `IFOOD_MERCHANT_IDS` só vale quando o evento omite o campo. O id entra cru no path (`/financial/v3.0/merchants/{merchant_id}/...`) com o bearer de finanças, e também na chave S3.

A reconciliação faz `requests.get` em `downloadPath` ou `downloadUrl` ou `url` ou `fileUrl`, timeout 120s, redirect ligado, corpo inteiro em memória, e grava no bucket. Não há allowlist de host nem teto de bytes. A chave `url` é genérica: qualquer campo com esse nome vira download. Quem consegue `InvokeFunction` escolhe o merchant e, se a resposta JSON trouxer uma URL, a Lambda busca essa URL na rede dela.

**Correção:** aceitar só UUID que esteja em `IFOOD_MERCHANT_IDS` (ou no retorno de `list_merchants` cruzado com essa lista). `quote` no path mesmo assim. Download só para host conhecido da iFood / S3 pré-assinado, `allow_redirects=False`, leitura em stream com teto (por exemplo 64 MB), e gravar sem seguir um segundo host.

`poll_order_events` não é chamado. Se alguém ligar, a fila de pedidos da loja (módulo Order) passa a ser lida por este job. Deixar o método fora do client até existir ack explícito e uma fila só deste consumidor.

### R5 — Sheets: `TRUNCATE` fora de transação

`execute` faz commit a cada statement. A ordem é `TRUNCATE dim_lojas` (commit), insert, e o mesmo para produtos e ficha. UUID inválido na coluna `merchant_id` (o código não valida; `_optional_uuid` só tira vazio) estoura no insert com a dimensão já vazia. As views de iFood perdem o nome da loja. Se existir FK com `ON DELETE CASCADE` para `dim_lojas` — o `CREATE TABLE` não está neste repo — o `TRUNCATE` leva os fatos junto.

**Correção:** uma transação: carregar em tabela de stage, validar UUID e campos obrigatórios, `DELETE` + `INSERT` (ou `TRUNCATE` + insert) e commit único. Falha dá rollback e a dimensão anterior fica. Não commitar o `TRUNCATE` sozinho.

### R6 — Itens de venda: sucesso antes dos complementos

Em `sales_items.py`, `mark_success` roda depois do upsert de itens e **antes** do upsert de choices. Choices usa `ON CONFLICT DO NOTHING`, então correção de linha antiga também não entra. Se o segundo upsert falha, o prefixo já tem `_SUCCESS` e o modo incremental pula o dia para sempre. O `conn.close()` não está em `finally` (em `sales.py` está).

**Correção:** um `try/finally` para a conexão; gravar `_SUCCESS` só depois dos dois upserts; choices em `DO UPDATE` nos campos que mudam. Teste: falha no segundo upsert não cria `_SUCCESS`.

### R7 — Cadeia de deploy das três Lambdas

`deploy_saipos.yml`, `deploy_ifood.yml` e `deploy_sheets.yml` baixam `cloudflared-linux-amd64` de `releases/latest`, sem versão e sem checksum, e colocam o binário no zip que a Lambda executa.

`db.py` sobe esse binário com `--service-token-id` e `--service-token-secret` na lista de argumentos. O segredo fica visível na linha de comando do processo. `stderr` vai para `DEVNULL`, então falha de túnel some.

O túnel troca o host do Neon por `127.0.0.1` e remove `channel_binding`. A conferência do certificado do Neon deixa de ser a do hostname real; quem garante o canal é o binário baixado no deploy. A URI local do MCP ainda pede `channel_binding=require`; a Lambda tira isso de propósito (comentário no código: o proxy não fecha TLS ponta a ponta do jeito que o Neon espera).

**Correção:** pin de release + checksum no repo. Token do Access por `CF_ACCESS_CLIENT_ID` / `CF_ACCESS_CLIENT_SECRET` no ambiente do processo, não no argv. Log de stderr em caso de falha, sem o segredo.

### R8 — Dado pessoal e fiscal no landing e no Neon

`transform_sale` persiste nome, e-mail, telefone, CPF/CNPJ, endereço completo e a chave da NFCe. O JSON cru da página vai para `ducadu-landing` (`save_json` / `save_bytes` sem `ServerSideEncryption` e sem lifecycle no código). iFood grava `raw_sale`, `raw_order`, `raw_review` e o corpo de settlements/anticipations. O mesmo bucket recebe o zip de deploy (`s3://ducadu-landing/deploy/`).

Não há `GRANT` mínimo nos SQL deste repo. O role que a Lambda usa é o que está em `DATABASE_URL`. Se for o owner, a função que sincroniza planilha também lê CPF.

**Correção:** SSE-KMS no bucket; prefixo de deploy em outro bucket; lifecycle do landing (o dado analítico fica no Neon, o cru expira). Role da Lambda sem ser owner: `INSERT/UPDATE/DELETE` nas tabelas de ingest, `SELECT` nas dimensões que ela precisa. Role do app de leitura sem a coluna de CPF, ou coluna separada com acesso explícito. Documentar a base legal (LGPD) de CPF, telefone e chave de NFCe; não logar linha de venda.

### R9 — Caixas (código desta branch, efeito no repo inteiro)

Está em `lambda/src/saipos_account/` e entra no job de `ingest-saipos` com `include_cashiers=true`. Cada execução faz login em `api.saipos.com` com a senha da conta e `force: true`, monta as linhas em memória e não grava (o upsert é a fatia 24.2). Isso invalida as outras sessões do mesmo usuário, inclusive o robô que usa a conta no browser. Invokes sobrepostos derrubam o token um do outro. O `ttl` do LoopBack é ignorado.

O loader `load_conta_credentials` lê constantes capturadas no import e faz fallback para `SAIPOS_CONTA_EMAIL` / `SAIPOS_CONTA_PASSWORD`. Com `SAIPOS_CONTA_ID` setado **depois** do import, a função devolve vazio (reproduzido com valor falso). Os scripts locais chamam `load_saipos_env()` tarde demais.

Outros pontos desse módulo, para não repetir o texto anterior: probe pode passar com loja `no_token`; schema só olha cinco registros e não roda no pull; filter sem `limit`; janela UTC colada em `-03:00`; fixture `cashier_api_sample.json` com nome, nota e valores reais; dinheiro em `float`; erro parcial responde 200.

**Correção:** default `include_cashiers=false` até o upsert existir; usuário só da Lambda; cache do `ttl`; `force` só na renovação; ler `os.getenv("SAIPOS_CONTA_ID")` depois do env file; fixture sintética. Desenho do upsert: transação, `competencia` no fuso de São Paulo, `DELETE` do movimento que sumiu, `Decimal`.

### R10 — Log e resposta

`ingest-saipos` e `ingest_ifood` fazem `print` do evento inteiro. Os três handlers devolvem `str(e)` no 500. Exceção do `psycopg` pode trazer a connection string. Login Saipos embute 200 caracteres do corpo. OAuth iFood embute 500 e `_oauth_available` imprime isso. Probe de caixas devolve `hint` com 120 caracteres do corpo upstream.

**Correção:** logar action, intervalo, loja/merchant e contagens. Corpo upstream e DSN ficam fora da exceção e do body. Código estável (`ifood_step_failed`, `sheets_forbidden`).

### R11 — Onde os segredos moram

Variáveis de ambiente da Lambda: `TOKEN_*` Saipos, `SAIPOS_CONTA_PWD`, `IFOOD_*_SECRET`, `DATABASE_URL`, `CF_CLIENT_SECRET`, `GOOGLE_SA_JSON_B64`, `SHEETS_SYNC_TOKEN`. Quem tem `lambda:GetFunctionConfiguration` lê tudo. A service account do Google no base64 vale o que esse principal tiver no GCP; o código não restringe escopo.

`ifood_credentials` cai no par legado `IFOOD_CLIENT_ID` / `SECRET` quando o par da categoria (finance, bi, review) está incompleto. Um app com mais escopo atende a chamada da categoria errada sem erro.

**Correção:** Secrets Manager, role de execução só com `GetSecretValue` desses ARNs. Sem fallback entre apps iFood: categoria sem par próprio falha. Service account com acesso só à planilha.

### R12 — GitHub Actions

Os três deploys são `workflow_dispatch` sem environment e sem reviewer. O workflow faz checkout da ref escolhida e chama `aws lambda update-function-code` com `AWS_ACCESS_KEY_ID` / `SECRET` estáticos. Quem pode disparar o workflow na branch que quiser publica essa branch em produção. `actions/checkout@v4` e `setup-python@v5` flutuam. `test_saipos.yml` não declara `permissions: contents: read` e só roda o pytest de caixas. Mudança em `sql/` não dispara teste.

**Correção:** OIDC com role que só faz `UpdateFunctionCode` da função certa e `PutObject` no prefixo de deploy. Environment com reviewer. Deploy só de `main`. `permissions: contents: read` no job de teste. Pin de action por SHA quando for mexer no workflow.

### R13 — Fuso

Os handlers usam `datetime.now(timezone.utc).date()` e `time.max` em UTC. Saipos manda esse instante como string sem offset (`%Y-%m-%dT%H:%M:%S`). Caixas cola a data UTC em `-03:00`. Entre 21:00 e 24:00 em São Paulo a data UTC já virou o dia. `lookback_days` não tem teto nas três funções: um invoke puxa o intervalo que quiser, com os tokens da função.

**Correção:** “hoje” em `America/Sao_Paulo`. Teto de 31 dias no schedule; backfill maior só com flag explícita e teto próprio (400). Rejeitar não numérico.

### R14 — Pagamentos em dois commits

`sales.py` faz upsert das vendas, `execute` (commit) do `DELETE FROM sale_payments`, depois insert. No intervalo, a venda fica sem pagamento. Se o insert falha, fica sem pagamento até a próxima execução completar. Com `incremental=true` e `_SUCCESS` ainda não gravado, a próxima execução refaz; o default do handler Saipos é `incremental=false`, então o horário seguinte cobre. O buraco existe em toda execução.

**Correção:** `DELETE` + `INSERT` na mesma transação, antes do commit. `_SUCCESS` depois do commit.

### R15 — Dependências

`requests==2.31.0` (maio/2023). Depois disso saíram CVE-2024-35195 (verificação de certificado em reuso de `Session`, corrigido em 2.32.0; o código usa `get`/`post` direto) e CVE-2024-47081 (`.netrc`, corrigido em 2.32.4). `boto3>=1.34` muda o zip a cada build. `pip install` no CI e no deploy não usa hash.

**Correção:** `requests` na 2.32 atual, `boto3` pinado, lockfile (`uv`).

### R16 — Corrida

Não há lock por loja/dia. Dois invokes (schedule + manual) fazem `delete_prefix` no mesmo prefixo e upsert em paralelo. No Sheets, dois `TRUNCATE` se intercalam. O nome do retry schedule é timestamp ao segundo: duas falhas no mesmo segundo, a segunda `create_schedule` falha e o retry se perde.

**Correção:** lock advisory no Postgres por `(loja, dia)` ou concorrência reservada 1 na Lambda enquanto o lock não existe. Nome do schedule com sufixo aleatório.

### R17 — SQL

`sql/003_admin_auth.sql` ainda cria `admin_users.password_hash`. `008` dropa. Quem aplicar a pasta em ordem errada, ou só o `003`, recria a tabela. As views (`006`, `009`) e `ifood_json_object` não são `SECURITY DEFINER` (bom) e não têm `GRANT`/`REVOKE`. O dado de pedido fica visível para qualquer role com `SELECT` no schema.

**Correção:** tirar `003` do caminho de migrate, ou um comentário de “não aplicar” que um runner respeite. `REVOKE ALL ON ... FROM PUBLIC` e `GRANT` explícito para o role do app. Confirmar no Neon que `admin_users` não existe.

### R18 — Caixas, restante

Coberto em R9. O que ainda falta no módulo, em uma linha cada: validar todos os registros antes do parse; paginar com `limit`/`skip` e falhar se a página vier cheia e a próxima não for lida; `probe_report_ok` exigir as quatro lojas; não guardar `raw` do login; `allow_redirects=False` e host `api.saipos.com`.

### R19 — Baixo

- `SAIPOS_STATUS_DATE_COLUMN` vai para a query string da Saipos sem allowlist. Restringir a `shift_date` e `updated_at`.
- Inventário está comentado em `ingest_job.py` e continua no zip.
- As três Lambdas recebem `src/` completo (código de login Saipos dentro do zip de Sheets, e o contrário). Separar o pacote por função quando o deploy for mexido.
- `deploy_sheets.yml` não apaga `package/` antes do `pip install` (runner limpo mascara isso).

## O que já está sólido

- Upserts de venda, item, iFood e Sheets usam SQL constante e `%s`. Não achei concatenação de SQL com input.
- `cloudflared` é `subprocess` com lista, sem `shell=True`.
- Token iFood tem cache com folga de 120s (`ifood/auth.py`). O login de caixas deveria seguir esse desenho.
- 401 no client iFood não entra no retry de 429/5xx.
- `.gitignore` cobre `env.txt`, `.env`, `*.json` (exceto a fixture de teste) e `scripts/`.
- Deploy não roda em todo push; só quando alguém dispara o workflow. Isso evita deploy acidental e, sem reviewer, também permite publicar branch arbitrária (R12).

## Testes

Hoje o CI roda `pytest tests/ -q` em `lambda/`, e os arquivos são `test_cashiers_parse.py`, `test_cashiers_schema.py`, `test_probe_report.py`. Nada disso sobe rede. Manter assim. Teste ao vivo fica em `workflow_dispatch`, com segredo mascarado e grep no log para falhar se a senha ou o access token aparecerem.

Meta: o mesmo job cobre os módulos abaixo, com `responses` ou `unittest.mock`. Sem Neon real no PR. Um job opcional, manual, sobe Postgres e aplica `sql/001`–`009`.

### Unidade

| Módulo | O que travar |
|--------|----------------|
| `test_http.py` | 429/503 tentam de novo; 401/404 não; redirect não é seguido; a mensagem de erro não contém `Authorization` |
| `test_handlers.py` | `lookback_days` acima do teto e valor não numérico → 400 e zero chamada externa; body de erro sem DSN e sem corpo upstream; evento com campo extra não é reimpresso cru |
| `test_sheets_auth.py` | URL sem `SHEETS_SYNC_TOKEN` → 403; header certo → chama o ingest; header errado → 403; invoke sem `requestContext` não é o foco deste teste (é IAM) |
| `test_sheets_load.py` | UUID inválido não chega no `TRUNCATE`; as três tabelas só trocam de conteúdo se as três cargas passam (mock da conexão: nenhum `commit` antes do fim) |
| `test_sales_payments.py` | `DELETE` e `INSERT` de pagamento na mesma transação; `_SUCCESS` só depois do commit |
| `test_sales_items.py` | exceção no upsert de choices não chama `mark_success`; choices em conflito atualiza quantidade |
| `test_ifood_merchants.py` | id fora da allowlist ou não-UUID é rejeitado e não monta URL; id da allowlist passa |
| `test_ifood_download.py` | host fora da lista não gera GET; redirect não é seguido; corpo maior que o teto aborta sem `put_object` |
| `test_ifood_steps.py` | uma etapa que levanta faz `main` levantar; etapa vazia (lista vazia, sem exceção) não é falha |
| `test_ifood_credentials.py` | par finance ausente não usa o client legado |
| `test_dates.py` | 21:30 em São Paulo ainda é o dia operacional; 00:30 UTC do dia seguinte cai no dia anterior em SP |
| `test_status_column.py` | `SAIPOS_STATUS_DATE_COLUMN=id_sale` é rejeitado |
| `test_db_dsn.py` | rewrite para `127.0.0.1` não coloca o segredo do Access numa string de log; a função que monta o argv não recebe o segredo (passa a ser env) |
| Caixas | auth, loader, parse de fuso e transferência, probe com as quatro lojas, paginação de 101 registros, handler com `include_cashiers` default `false` |

### Integração

Um teste por função, HTTP e S3 mockados, Postgres real só no job manual:

1. **Saipos.** Uma página de vendas com cliente e dois pagamentos. Segunda execução incremental não duplica venda. Falha no insert de pagamento deixa a venda com os pagamentos anteriores (rollback). Item + choice: falha no choice não grava `_SUCCESS`.
2. **iFood.** Login OAuth uma vez para duas páginas de sales. Merchant do evento fora da lista não chama a API. Reconciliação com `downloadPath` no host permitido grava o objeto; com `url` em host externo não grava. Etapa 500 no meio faz o handler devolver 500, não 200.
3. **Sheets.** Três abas válidas substituem as dimensões numa transação. Aba com `merchant_id` lixo não altera `dim_lojas`. Chamada HTTP sem token não abre conexão.
4. **Caixas (quando o upsert existir).** Duas execuções, uma linha por PK; movimento ausente no segundo payload é apagado; `competencia` é a data em São Paulo; login mockado uma vez só.
5. **SQL.** Aplicar `007` → `006` → `009` num banco vazio (sem passar pelo `003`, ou passando e exigindo que `008` tenha dropado `admin_users`). A view de pedido responde com `loja_nome` quando `dim_lojas.merchant_id` existe.

## Ordem

1. Rotacionar `neondb_owner` e tirar esse role do MCP.
2. Sheets fail-closed; iFood falha o invoke quando um passo falha; allowlist de merchant; download com host e teto; transação no lugar do `TRUNCATE` solto; `_SUCCESS` de itens só depois dos choices.
3. Pin e checksum do `cloudflared`; segredo do túnel fora do argv; OIDC e deploy só de `main`.
4. Redaction de log/resposta; segredos no Secrets Manager; `requests` / `boto3` pinados; teto de lookback e fuso de São Paulo.
5. Caixas desligados no horário até existir usuário próprio, cache de `ttl` e upsert.
6. SSE-KMS, lifecycle do landing, role de banco que não é owner.
7. A suíte da tabela acima no workflow único, com o job de SQL manual.
