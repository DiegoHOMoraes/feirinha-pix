# 🌵 Feirinha Pix

Loja online de comidas típicas de Pernambuco (bolo de rolo, queijo coalho, tapioca…) com **pagamento via Pix integrado ao gateway Juntos Se Faz** em ambiente sandbox.

Projeto desenvolvido para o desafio técnico de **Desenvolvedor Full Stack Júnior**.

![Loja](docs/loja.png)

## Objetivo

Mostrar um fluxo de pagamento completo e confiável, de ponta a ponta:

1. o cliente monta o pedido e informa nome e e-mail;
2. o back-end calcula o total, salva o pedido e cria a cobrança Pix no gateway;
3. a tela mostra o Pix copia e cola e acompanha o status do pagamento;
4. o pedido termina como **Pago**, **Recusado** ou **Falhou**, e todo o histórico fica salvo.

## Tecnologias

| Camada | Tecnologias |
|---|---|
| Back-end | Python 3.12+, Django 5.1, Django REST Framework, SQLite, requests |
| Front-end | React 19, TypeScript, Vite |
| Testes | Django test runner (API e gateway), Vitest (front-end) |
| Infra | Docker, Docker Compose, Gunicorn, Nginx |

## Funcionalidades

- Catálogo de produtos e carrinho com controle de quantidade.
- Checkout com validação no front (feedback imediato) **e** no back (a que vale).
- Criação da cobrança Pix no gateway Juntos Se Faz, com exibição do código copia e cola e botão de copiar.
- Status do pagamento com consulta automática ao gateway a cada 5 segundos e botão "Atualizar status".
- Simulação de **aprovação** ou **recusa** do Pix no sandbox (o código de teste não pode ser pago de verdade).
- Histórico de pedidos ("Meus pedidos") e linha do tempo de cada pagamento (criação, consultas, simulações, webhooks).
- Webhook para receber notificações de status do gateway, protegido por segredo.
- Tratamento de erros com mensagens claras: gateway fora do ar, token inválido, limite de requisições, timeout, dados inválidos.
- Layout responsivo (celular e desktop).
- Painel administrativo do Django para ver pedidos, itens e eventos.

| Pix gerado | Pagamento aprovado |
|---|---|
| ![Pix](docs/pix.png) | ![Aprovado](docs/aprovado.png) |

## Gateway escolhido: Juntos Se Faz

Escolhi a **Juntos Se Faz** porque o sandbox tem cadastro próprio e gratuito, uma API REST simples (JSON e Bearer token) e documentação pública em <https://www.juntosefaz.com.br/gateway/docs>.

### Como a integração funciona

```
React ──► Django API ──► payments/services.py ──► gateways/juntosefaz.py ──► API Juntos Se Faz
                              │
                              └──► banco de dados (pedidos, itens, eventos)
```

- **Interface de gateway** (`backend/payments/gateways/base.py`): o sistema só conhece um contrato com `create_pix`, `get_payment` e `simulate`. A classe `JuntosSeFazGateway` implementa esse contrato. Para adicionar outro gateway (por exemplo, Pagsmile), basta criar uma nova classe e registrá-la em `gateways/__init__.py`, sem mexer em views ou regras de negócio.
- **Criar pagamento:** `POST /api/v1/pix` com `amount`, `currency: "BRL"`, `method: "pix"`, `reference` (o ID do nosso pedido), `description`, `name` e `email`. A resposta traz `id`, `status` (`pending`) e `pix_code`, que ficam salvos no pedido.
- **Consultar pagamento:** `GET /api/v1/pix/:id`.
- **Simular resultado (sandbox):** `POST /api/v1/pix/:id/approve` ou `/decline`. Se a ação não existir no staging (`endpoint_not_found`), a simulação é registrada só do nosso lado e o evento é marcado como `local_simulation`.
- **Autenticação:** `Authorization: Bearer <token>`. O token fica apenas na variável de ambiente `JUNTOSEFAZ_API_TOKEN`.
- **Erros documentados** e tratados: `invalid_token` (401), `invalid_amount` (422), `endpoint_not_found` (404), `sandbox_unavailable` (503), limite de 120 req/min (429), além de timeout e falha de conexão.

### Decisões importantes

- **O banco de dados é a fonte da verdade.** O staging da Juntos Se Faz não guarda estado: o `GET` sempre devolve `pending`. Por isso o status oficial do pedido fica no nosso banco, e cada mudança é registrada em `PaymentEvent`.
- **Regra de status:** um pagamento só sai de `pending` para um estado final (`approved`, `declined` ou `failed`) e nunca volta atrás. Uma consulta que devolve `pending` não "desfaz" um pedido já pago (`Order.apply_status`).
- **O preço vem sempre do banco.** O front envia apenas `product_id` e `quantity`. O total é calculado no back-end, então o cliente não consegue alterar o valor pela requisição.
- **Nada de pedido sem cobrança.** O pedido e a criação do Pix rodam na mesma transação. Se o gateway falhar, o pedido é desfeito.
- **Dinheiro em `Decimal`**, nunca `float`. A conversão para número só acontece na hora de enviar ao gateway.
- **Gateway `mock`:** com `PAYMENT_GATEWAY=mock` o projeto roda sem token e sem internet. É o modo usado nos testes automatizados.

## Segurança e validação

- Credenciais e `SECRET_KEY` só por variáveis de ambiente. O `.env` está no `.gitignore` e o repositório traz apenas `.env.example`.
- Validação de todos os campos com serializers do DRF: nome, e-mail, produtos existentes e ativos, quantidade de 1 a 50, no máximo 20 itens por pedido, itens repetidos somados.
- Pedidos identificados por **UUID**, não por ID sequencial, para não dar para "chutar" pedidos de outras pessoas.
- **CORS** restrito à origem do front-end e **rate limit** por IP na API (`API_RATE_LIMIT`).
- Webhook validado por segredo compartilhado (`X-Webhook-Secret`), comparado com `hmac.compare_digest` para evitar timing attack. Sem segredo configurado, o webhook fica desligado.
- Erros do gateway e exceções internas são registrados no log. O cliente recebe só uma mensagem amigável, sem stack trace nem resposta crua do gateway.
- Em produção (`DJANGO_DEBUG=False`): cookies seguros, `nosniff` e `X-Frame-Options: DENY`. A simulação pode ser desligada com `ALLOW_PAYMENT_SIMULATION=False`.

## Como rodar localmente

### Pré-requisitos

- Python 3.12+ e Node.js 20+, **ou** Docker.
- Token do sandbox: crie a conta em <https://www.juntosefaz.com.br/gateway/conta?tab=cadastro>. Se ainda não tiver token, use `PAYMENT_GATEWAY=mock`.

### 1. Back-end

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    |    Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # edite o .env e cole seu token
python manage.py migrate
python manage.py seed_products
python manage.py runserver    # API em http://localhost:8000/api/
```

Opcional: `python manage.py createsuperuser` e acesse <http://localhost:8000/admin/>.

### 2. Front-end

```bash
cd frontend
cp .env.example .env
npm install
npm run dev                   # http://localhost:5173
```

### Com Docker

```bash
cp backend/.env.example backend/.env   # edite o token
docker compose up --build
# Front: http://localhost:5173  ·  API: http://localhost:8000/api/
```

### Testes

```bash
cd backend && python manage.py test     # API, regras de status, webhook e cliente do gateway
cd frontend && npm test                 # funções utilitárias do front
```

## Variáveis de ambiente

**`backend/.env`**

| Variável | Descrição | Exemplo |
|---|---|---|
| `DJANGO_SECRET_KEY` | Chave secreta do Django (obrigatória com DEBUG=False) | `uma-chave-longa` |
| `DJANGO_DEBUG` | Modo de desenvolvimento | `True` |
| `DJANGO_ALLOWED_HOSTS` | Hosts aceitos | `localhost,127.0.0.1` |
| `CORS_ALLOWED_ORIGINS` | Origens do front-end | `http://localhost:5173` |
| `PAYMENT_GATEWAY` | `juntosefaz` ou `mock` | `juntosefaz` |
| `JUNTOSEFAZ_API_URL` | URL base da API | `https://www.juntosefaz.com.br/gateway/api/v1` |
| `JUNTOSEFAZ_API_TOKEN` | Token do staging (**não versionar**) | — |
| `GATEWAY_TIMEOUT_SECONDS` | Timeout das chamadas ao gateway | `10` |
| `ALLOW_PAYMENT_SIMULATION` | Libera os botões de simulação | `True` |
| `WEBHOOK_SECRET` | Segredo do webhook (vazio = desligado) | — |
| `API_RATE_LIMIT` | Limite por IP | `60/min` |

**`frontend/.env`**

| Variável | Descrição | Exemplo |
|---|---|---|
| `VITE_API_URL` | URL da API | `http://localhost:8000/api` |

## Documentação da API

Todas as respostas são JSON. Os erros seguem sempre o mesmo formato:

```json
{ "error": { "code": "validation_error", "message": "Dados inválidos.", "details": { "customer_email": ["Insira um endereço de email válido."] } } }
```

| Método | Rota | Descrição |
|---|---|---|
| GET | `/api/health/` | Status da API, gateway em uso e se a simulação está ativa |
| GET | `/api/products/` | Lista os produtos ativos |
| POST | `/api/orders/` | Cria o pedido e a cobrança Pix |
| GET | `/api/orders/?ids=<uuid>,<uuid>` | Histórico com os pedidos informados |
| GET | `/api/orders/<uuid>/` | Detalhes do pedido (itens, Pix e linha do tempo) |
| POST | `/api/orders/<uuid>/sync/` | Consulta o status no gateway |
| POST | `/api/orders/<uuid>/simulate/` | Sandbox: `{"outcome": "approved" \| "declined"}` |
| POST | `/api/webhooks/payments/` | Notificação do gateway: `{"id": "pix_...", "status": "approved"}` com o cabeçalho `X-Webhook-Secret` |

Exemplo de criação:

```bash
curl -X POST http://localhost:8000/api/orders/ \
  -H "Content-Type: application/json" \
  -d '{"customer_name":"Diego Moraes","customer_email":"diego@example.com","items":[{"product_id":1,"quantity":2}]}'
```

Códigos de resposta: `201` criado, `400` dados inválidos, `404` não encontrado, `409` pedido já finalizado, `429` limite da API, `502` erro do gateway, `503` gateway indisponível ou com limite atingido.

## Estrutura do projeto

```
backend/
  config/                 configurações do Django (settings via variáveis de ambiente)
  payments/
    gateways/             base.py (contrato), juntosefaz.py (integração), mock.py
    models.py             Product, Order, OrderItem, PaymentEvent
    services.py           regras de negócio (checkout, sync, simulação, webhook)
    serializers.py        validação de entrada e formato de saída
    views.py / urls.py    endpoints REST
    exceptions.py         formato único de erro
    tests/                testes automatizados
frontend/src/
  components/             Shop (catálogo e checkout), OrderView (Pix e status), History, StatusBadge
  api.ts                  cliente HTTP com tratamento de erro
  utils.ts                formatação, validação, histórico local
docker-compose.yml
```

## Uso de Inteligência Artificial

- **Ferramenta:** Claude (Anthropic).
- **Etapas:** leitura e resumo da documentação do gateway, planejamento da arquitetura, geração do código do back-end e do front-end, escrita dos testes automatizados e rascunho deste README.
- **Partes com apoio de IA:** praticamente todo o código, em especial o cliente do gateway (`gateways/juntosefaz.py`), a camada de serviços, os serializers, os componentes React, o CSS e os testes.
- **Objetivo:** entregar um app completo dentro do prazo e concentrar o meu tempo nas decisões de negócio: banco como fonte da verdade, regra de status irreversível, preço calculado no back-end e transação pedido + Pix.
- **Revisão e validação:**
  - 23 testes automatizados no back-end (API, regras de status, webhook e cliente do gateway, com as respostas de exemplo da documentação da Juntos Se Faz) e 4 no front-end;
  - lint e build do front-end;
  - teste manual do fluxo completo no navegador com o gateway `mock`: criar pedido, copiar o Pix, simular aprovação e recusa, histórico e mensagens de erro.
  - Para rodar contra o sandbox real da Juntos Se Faz, basta configurar `JUNTOSEFAZ_API_TOKEN`; o cliente segue o formato de requisição, autenticação e erros da documentação oficial.

## Melhorias futuras

- Autenticação de usuário (hoje o histórico fica salvo no navegador pelos UUIDs dos pedidos).
- Segunda integração (Pagsmile) usando a mesma interface de gateway.
- Validação de assinatura HMAC no webhook, quando o gateway oferecer.
- PostgreSQL e deploy (Render, Railway ou Fly.io).
- Testes de componentes React e testes end-to-end.

## Link do app hospedado

Ainda não publicado. Para rodar, siga a seção "Como rodar localmente".
