# cloud-triage-with-lang-graph — Assistente Cloud de Triagem Logística

Cópia do `cloud-triage-with-lang-chain`. As chamadas ao DeepSeek e à OpenAI continuam no LangChain. O que muda é a ordem do worker: cache, classificar, buscar e responder são nós de um `StateGraph` em `source/application/triage_graph.py`. Se o cache já tem a resposta, a aresta condicional pula os modelos e vai direto para o fim.

Caso de estudo FilaFácil Logística ("Cloud AI Operations Foundation"). A API recebe a mensagem de um cliente, operador ou parceiro e responde 202 na hora. Um worker então classifica a mensagem (pickup, delivery, incident ou other) com o DeepSeek, busca as regras internas no pgvector (embeddings da OpenAI), gera a resposta ao operador e a entrega por webhook assinado.

A documentação do projeto e das decisões fica em [index.html](index.html).

## Estrutura

```
source/
  domain/          regras puras: entidades, mascaramento, preços, política de retry (nenhum framework)
  application/     casos de uso: receber, processar, finalizar, entregar webhook, sweep, catálogo
  infrastructure/  Postgres/pgvector, SQS, Redis, DeepSeek, OpenAI, webhook, sanitizador, settings
  interfaces/      API (FastAPI), worker, CLI, função serverless (Lambda)
migrations/        SQL (9 tabelas; tabelas de auditoria append-only por trigger)
prompts/           prompts versionados (classify_v1, answer_v1)
documents/         base de regras fictícias, indexada no pgvector
samples/           12 mensagens de exemplo com o resultado esperado
tools/             receptor de webhook local e smoke test
tests/             unit (sem serviços) e integration (Postgres, Redis, ElasticMQ)
infra/             Terraform: bootstrap (bucket de estado), network (VPC), modules/environment, envs/{dev,staging,prod}
```

## Rodar localmente

Requisitos: Docker com Compose e Python 3.13 (para os testes e as ferramentas no host).

```bash
cp .env.example .env
chmod 600 .env
# Preencha API_KEY e WEBHOOK_HMAC_SECRET (cada uma com no mínimo 32 caracteres):
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

Há dois modos de modelo:

| MODEL_MODE | O que faz | Quando usar |
|---|---|---|
| `fake` | Modelos simulados (chat model do LangChain por palavras-chave e embeddings por hash). Toda resposta começa com `[simulado]`. Só é aceito com `ENVIRONMENT=local`. | Desenvolver e testar sem chaves |
| `real` | DeepSeek `deepseek-flash` e OpenAI `text-embedding-3-small`. Exige `DEEPSEEK_API_KEY` e `OPENAI_API_KEY`. | Validar os modelos de verdade |

Ao trocar de modo, rode `ingest` de novo: os embeddings simulados e os reais não são compatíveis.

```bash
docker compose up -d --build
docker compose ps          # api "healthy"
```

| Serviço | Porta no host |
|---|---|
| API | 8000 |
| Postgres + pgvector | 5440 |
| Redis | 6390 |
| ElasticMQ (SQS local) | 9324 (console 9325) |
| Receptor de webhook | 8090 |

Na partida, a API aplica as migrations e sincroniza os prompts. O worker também indexa os documentos.

### Usar a API

```bash
KEY=$(grep ^API_KEY= .env | cut -d= -f2)

curl -s -X POST localhost:8000/requests \
  -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"sender_type":"customer","message":"Meu pedido 4521 não chegou em Campinas"}'
# {"id":"...","status":"received"}

curl -s localhost:8000/requests/<id> -H "X-API-Key: $KEY"

# Reenvio manual do webhook: only=failed (padrão) ou only=pending; uma vez por minuto
curl -s -X POST "localhost:8000/requests/<id>/webhook-retries?only=failed" -H "X-API-Key: $KEY"

curl -s localhost:8090/received   # o que o receptor local recebeu
```

| Código | Quando |
|---|---|
| 401 `{"detail":"Não autorizado"}` | Chave ausente ou errada (a mesma resposta nos dois casos) |
| 422 | Entrada inválida |
| 404 | Id inexistente ou malformado |
| 409 | Reenvio pedido enquanto a requisição ainda está em received/processing |
| 429 | Mais de 60 chamadas/min por IP, ou reenvio antes de 1 minuto |
| 503 | Banco ou fila indisponível |

`/health` não exige chave.

O receptor local permite simular falhas: `curl "localhost:8090/control?fail=2&status=503"` faz as próximas 2 entregas falharem com 503. Também aceita `retry_after=`, e `/reset` volta ao normal.

### Testes

```bash
uv venv .venv --python 3.13 && uv pip install -r requirements-dev.txt --python .venv
.venv/bin/pytest -q                  # unit + integration
.venv/bin/pytest -q tests/unit       # sem serviços
```

Os testes de integração usam um banco próprio (`cloud_triage_test`, recriado a cada execução), filas próprias (`cloud-triage-test-*`) e o Redis db 1. Se os serviços do Compose estiverem desligados, eles são pulados.

Smoke test contra a stack rodando:

```bash
.venv/bin/python tools/smoke.py      # envia os 12 exemplos e confere tipo, status e webhook
```

### CLI

No host, com a stack de pé. Dentro do container, use `docker compose exec worker python -m interfaces.cli.main ...`.

```bash
PYTHONPATH=source .venv/bin/python -m interfaces.cli.main migrate
PYTHONPATH=source .venv/bin/python -m interfaces.cli.main sync-prompts
PYTHONPATH=source .venv/bin/python -m interfaces.cli.main ingest
PYTHONPATH=source .venv/bin/python -m interfaces.cli.main usage --days 7      # tokens e custo por etapa/modelo
PYTHONPATH=source .venv/bin/python -m interfaces.cli.main evaluate            # roda samples/ e salva evaluations/<env>-<ts>.json
PYTHONPATH=source .venv/bin/python -m interfaces.cli.main history <id>        # eventos, inferências e entregas de uma requisição
```

### Parar

```bash
docker compose down        # mantém os dados
docker compose down -v     # apaga os volumes também
```

## Deploy na AWS (sa-east-1)

Nada deste trecho foi executado ainda. Os comandos criam recursos pagos. A decisão é subir uma vez, testar e destruir.

Pré-requisitos: AWS CLI autenticada, Terraform >= 1.10 e Docker.

1. **Bucket de estado.** O estado contém a chave gerada, por isso fica em um bucket privado e criptografado.
   ```bash
   cd infra/bootstrap && terraform init && terraform apply
   cp ../backend.hcl.example ../backend.hcl    # preencha o bucket mostrado na saída
   ```
2. **Rede compartilhada.** Uma VPC, subnets por ambiente e um NAT.
   ```bash
   cd ../network && terraform init -backend-config=../backend.hcl
   terraform apply -var owner=<seu nome>
   ```
3. **Ambiente** (exemplo: dev). Crie `infra/envs/dev/local.auto.tfvars`, que é ignorado pelo git:
   ```hcl
   state_bucket = "cloud-triage-tfstate-<account id>"
   owner        = "<seu nome>"
   ```
   Troque `webhook_url` em `terraform.tfvars` pelo destino real (precisa ser https). Depois:
   ```bash
   cd ../envs/dev && terraform init -backend-config=../../backend.hcl
   terraform apply -target=module.environment.aws_ecr_repository.app   # o repositório precisa existir antes da imagem
   ../../scripts/push_image.sh dev
   terraform apply
   ```
4. **Chaves dos modelos.** Os segredos são criados vazios. Cole os valores e reinicie os serviços:
   ```bash
   aws secretsmanager put-secret-value --secret-id cloud-triage-dev-deepseek-key --secret-string file://<arquivo com a chave>
   aws secretsmanager put-secret-value --secret-id cloud-triage-dev-openai-key   --secret-string file://<arquivo com a chave>
   ../../scripts/push_image.sh dev     # ou: aws ecs update-service ... --force-new-deployment
   ```
   Enquanto as chaves não existirem, as tasks não sobem. O ECS falha ao ler um segredo sem valor.
5. **Ler a chave de acesso** (`X-API-Key`) e testar:
   ```bash
   aws secretsmanager get-secret-value --secret-id cloud-triage-dev-api-key --query SecretString --output text
   # JSON {"current": "...", "previous": ""}: use "current"
   python3 tools/smoke.py --api "$(terraform output -raw api_url)" --receiver <seu receptor>
   ```
6. **Custos por ambiente.** Ative uma vez a tag de alocação de custo `environment` em Billing. Sem isso, o budget `cloud-triage-<env>-budget` não tem o que filtrar.

### Rotação da chave de acesso (manual)

```bash
infra/scripts/rotate_api_key.sh dev start    # nova chave em current; a antiga continua aceita em previous
# entregue a nova chave aos clientes
infra/scripts/rotate_api_key.sh dev finish   # a antiga deixa de valer
```

O script nunca imprime a chave. O ECS só lê segredos quando uma task inicia, por isso o script reinicia os serviços.

### Alarmes

Os alarmes ficam só no CloudWatch e nenhum SNS é criado:

- `cloud-triage-<env>-auth-rejected`: 10 ou mais rejeições em 5 min.
- `cloud-triage-<env>-webhook-exhausted`
- `cloud-triage-<env>-dlq-not-empty`

Para notificar, crie um tópico SNS e passe o ARN em `alarm_actions` no `terraform.tfvars` do ambiente. O painel fica em `cloud-triage-<env>-dashboard`.

### Destruir (ordem inversa)

```bash
cd infra/envs/prod && terraform destroy      # e staging, dev
cd ../../network && terraform destroy -var owner=<seu nome>
cd ../bootstrap && terraform destroy         # só depois que nenhum estado precisar mais dele
```

## Limites e custos

- **Timeout dos modelos:** 60 s.
- **Uso dos limites dos provedores:** o projeto usa 30% do total, controlado no Redis:

  | Ambiente | Parcela | DeepSeek (concorrência) | OpenAI (RPM / TPM) |
  |---|---|---|---|
  | dev | 15% | 375 | 450 / 150k |
  | staging | 10% | 250 | 300 / 100k |
  | prod | 5% | 125 | 150 / 50k |

- **Custo estimado de cada inferência:** gravado na tabela `inferences`. Preços do deepseek-flash por 1M tokens: $0,15 de entrada, $0,003 de entrada em cache e $0,60 de saída, com o dobro no horário de pico. Embeddings custam $0,02 por 1M tokens.
- **Cache de respostas:** Redis por 1 h. A chave inclui a versão dos prompts, os modelos e a versão dos documentos.

## Desvios e lacunas conhecidas

- **Sem quotas por cliente.** Decisão tomada no planejamento, mas o PDF pede quotas. Existe só o rate limit de 60/min por IP, que não havia sido decidido antes.
- **`answer` é um objeto** `{summary, suggested_action, needs_human}`, e não o texto simples do exemplo antigo.
- **Colunas a mais:** `requests` ganhou `answer_summary`, `suggested_action`, `needs_human`, `error_code` e `processing_attempts`. `inferences.request_id` aceita nulo, e a etapa `embed_documents` foi adicionada para a indexação.
- **O modo `fake` existe** porque não há chaves dos modelos nesta máquina. O modo `real` não foi testado localmente. Para testar, preencha `DEEPSEEK_API_KEY` e `OPENAI_API_KEY`, use `MODEL_MODE=real`, rode `ingest` e depois `smoke`.
- **Sem certificado, o ALB atende só HTTP** e a chave trafega sem criptografia. Informe `certificate_arn` para ligar o HTTPS com redirecionamento.
- **O alerta de budget existe, mas não notifica ninguém** enquanto `budget_alert_emails` estiver vazio.
- **Uma VPC compartilhada** pelos três ambientes. Em um projeto real, o recomendado é uma conta por ambiente.
- **O Terraform foi validado** (`fmt` e `validate`), mas nunca rodou `plan`/`apply` contra a AWS.
