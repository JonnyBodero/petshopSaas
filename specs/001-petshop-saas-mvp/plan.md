# Implementation Plan: petshopSaas MVP

**Branch**: `001-petshop-saas-mvp` | **Date**: 2026-12-25 | **Spec**: [spec.md](./spec.md)

**Note**: Plano técnico do MVP; a implementação só deve começar após a geração e aprovação
das tarefas em `tasks.md` (`/speckit.tasks`).

## Summary

Implementar o backend do petshopSaas como um serviço multi-tenant em Python 3.12+ com FastAPI,
Pydantic v2, SQLAlchemy 2.0 síncrono, PostgreSQL 15+ e migrations Alembic, executável localmente
com Docker Compose. O MVP cobre cadastro self-service de petshop e Admin, autenticação JWT com
`tenant_id` e perfil, gestão de usuários, tutores e pets com busca e histórico, catálogo de
serviços, agenda de banho e tosa com bloqueio de conflitos, produtos e estoque, PDV e financeiro
básico.

O isolamento entre tenants é obrigatório em todas as camadas e no banco: `tenant_id` é sempre
derivado do contexto autenticado, repositórios exigem escopo explícito, FKs compostas impedem
vínculos cruzados e acessos a IDs de outro tenant retornam 404 sem revelar existência. Operações
críticas — cadastro de tenant + Admin, agendamento concorrente, finalização de venda,
cancelamento com devolução de estoque e estorno — rodam em transações atômicas com bloqueios de
linha e rollback completo em falha. Preços e totais usam `Decimal`/`NUMERIC(12,2)`, sem
ponto flutuante; timestamps são armazenados em UTC e exibidos no fuso IANA do estabelecimento.
Não há frontend neste MVP. As decisões detalhadas estão em `research.md`, o modelo em
`data-model.md`, os contratos em `contracts/api.md` e o roteiro de validação em `quickstart.md`.

## Technical Context

**Language/Version**: Python 3.12+.

**Primary Dependencies**: FastAPI, Uvicorn, Pydantic v2, pydantic-settings, SQLAlchemy 2.0
(modo síncrono), `psycopg` v3, Alembic, PyJWT, `pwdlib[argon2]`. Desenvolvimento/testes:
`pytest`, `httpx` (para `TestClient`) e ferramentas de tipagem/qualidade (`mypy`/`ruff`).
Dependências declaradas e travadas com `uv` em `backend/pyproject.toml` e `backend/uv.lock`.

**Storage**: PostgreSQL 15+ exclusivamente. Chaves primárias `UUID`; dinheiro em
`NUMERIC(12,2)`; timestamps em `TIMESTAMPTZ` normalizados para UTC; enums como `VARCHAR` com
`CHECK`; constraints e índices definidos em `data-model.md` e aplicados somente por migrations
Alembic.

**Testing**: `pytest` com `TestClient` do FastAPI contra PostgreSQL real de teste
(`TEST_DATABASE_URL`), com migrations Alembic e limpeza entre testes. Suítes `tests/unit/`,
`tests/integration/` e `tests/security/`. Sem SQLite ou mocks de banco nos testes de integração;
testes de concorrência usam múltiplas sessões/threads.

**Target Platform**: contêineres Linux orquestrados por Docker Compose (`api` + `db`), com
volume persistente para o PostgreSQL e healthcheck.

**Project Type**: web-service/backend; monorepo simples com apenas `backend/` e arquivos de
infraestrutura na raiz.

**Performance Goals**: buscas de tutores e filtros de agenda em menos de 2 segundos (SC-002,
SC-008); onboarding completo em menos de 3 minutos (SC-001); cadastro de tutor + pet em menos de
2 minutos (SC-002); venda de até 10 itens em menos de 2 minutos (SC-004). As garantias de
correção concorrente e atomicidade têm prioridade sobre throughput; não há meta adicional de
requisições por segundo no MVP.

**Constraints**: isolamento absoluto por tenant (SC-005, FR-009/FR-034); perfis fixos `admin`,
`attendant` e `professional`; JWT com `tenant_id`, carga do usuário no banco a cada requisição e
bloqueio por `PASSWORD_CHANGE_REQUIRED`; e-mail de login globalmente único; somente Admin
redefine senhas; sem enumeração de e-mails no login; uma única forma de pagamento por venda;
sem descontos ou pagamentos divididos; preço de serviço não congelado no agendamento; soft
delete em usuários, tutores, pets, serviços e produtos, sem exclusão física; sempre ao menos um
Admin ativo por tenant; erros sempre em pt-BR sem detalhes internos; segredos somente em
variáveis de ambiente; `.env` fora do versionamento; nenhuma mudança de schema fora de Alembic.

**Scale/Scope**: petshops de pequeno e médio porte; 3 perfis de acesso; 11 entidades de dados
(`tenants`, `users`, `tutors`, `pets`, `services`, `appointments`, `products`,
`stock_movements`, `sales`, `sale_items`, `financial_entries`); 5 histórias de usuário; 36
requisitos funcionais (FR-001–FR-036) e 10 critérios de sucesso (SC-001–SC-010). Fora do escopo:
frontend, NF-e/NFS-e, gateways/maquininhas, e-mail, WhatsApp, prontuário veterinário clínico,
reagendamento, cancelamento parcial, edição/exclusão de lançamentos financeiros manuais e
descontos.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

**Avaliação pré-Fase 0**: PASS — nenhuma violação aos princípios I–V nem às restrições adicionais.
**Reavaliação pós-Fase 1**: PASS — o modelo de dados, os contratos e o roteiro de validação
preservam os gates abaixo; não há desvios a justificar em Complexity Tracking.

| Princípio | Requisito da constituição | Evidência no plano/artefatos | Status |
|-----------|---------------------------|------------------------------|--------|
| I. Arquitetura e Multi-tenancy | Camadas API → Services → Repositories/Models; todo dado e operação isolados por `tenant_id` | Rotas apenas validam entrada e delegam a services; repositórios exigem `tenant_id`; `tenant_id` vem do JWT/usuário; FKs compostas `(tenant_id, *_id)`; consultas cruzadas retornam 404; testes de segurança por recurso/perfil | PASS |
| II. Stack Técnica | Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0 (um único modo), PostgreSQL 15+, Alembic, Docker Compose, uv ou Poetry | Stack definida acima com SQLAlchemy síncrono + `psycopg` em todo o projeto; PostgreSQL exclusivo; schema somente via Alembic; `docker-compose.yml` com `api` e `db`; `uv` com lockfile | PASS |
| III. Padrões de Código e Qualidade | Tipagem estática; identificadores/tabelas/colunas em inglês; mensagens e documentação em pt-BR; sem lógica de negócio nas rotas; segredos via ambiente e `.env` não versionado | Funções, schemas e retornos tipados; nomes técnicos em inglês; erros e artefatos de documentação em pt-BR; rotas finas; serviços concentram regras; configuração por `pydantic-settings`; `.env` no `.gitignore` e `.env.example` sem segredos reais | PASS |
| IV. Testes e Confiabilidade | `pytest` cobrindo fluxos críticos e isolamento; validação de entrada, erros HTTP explícitos e testes antes de concluir | Estratégia de testes unit/integration/security contra PostgreSQL real; matriz de acesso cruzado; testes de concorrência para agenda, PDV e cancelamento; handler global de erros com códigos estáveis e mensagens pt-BR; validação Pydantic + services; critérios de conclusão exigem testes verdes | PASS |
| V. Simplicidade e Evolução | Sem abstrações prematuras ou dependências desnecessárias | Um único backend e um único banco; sem RLS, filas, cache, microserviços, async desnecessário ou frontend; locks de linha e constraints nativas resolvem os requisitos | PASS |

**Restrições adicionais verificadas**: PostgreSQL é o único banco e todas as mudanças de schema
serão migrations Alembic versionadas; o tenant é sempre derivado do contexto autenticado, nunca de
header/query/body; credenciais, tokens e segredos não são versionados; dependências são
declaradas e travadas no gerenciador escolhido (`uv`); mensagens de erro e documentação são em
pt-BR.

## Project Structure

### Documentation (this feature)

```text
specs/001-petshop-saas-mvp/
├── plan.md              # Este arquivo (/speckit.plan)
├── research.md          # Fase 0 (/speckit.plan)
├── data-model.md        # Fase 1 (/speckit.plan)
├── quickstart.md        # Fase 1 (/speckit.plan)
├── contracts/
│   └── api.md           # Contratos REST por domínio
├── checklists/
│   └── requirements.md  # Checklist da especificação
├── feature.json
├── spec.md
└── tasks.md             # Fase 2 (/speckit.tasks — NÃO criado por /speckit.plan)
```

### Source Code (repository root)

```text
petshopSaas/
├── docker-compose.yml
├── .env.example
├── .gitignore
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── uv.lock
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       └── 0001_initial_schema.py
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── config.py          # Settings via pydantic-settings/env
│   │   │   ├── database.py        # Engine, Session, transação
│   │   │   ├── security.py        # Argon2id, JWT, senha temporária
│   │   │   ├── dependencies.py    # Sessão, usuário atual, tenant, RBAC
│   │   │   ├── errors.py          # AppError + handlers globais pt-BR
│   │   │   └── time.py            # UTC, IANA, limites de dia/período
│   │   ├── models/
│   │   │   ├── base.py
│   │   │   ├── enums.py
│   │   │   ├── tenant.py
│   │   │   ├── user.py
│   │   │   ├── tutor.py
│   │   │   ├── pet.py
│   │   │   ├── service.py
│   │   │   ├── appointment.py
│   │   │   ├── product.py
│   │   │   ├── stock_movement.py
│   │   │   ├── sale.py
│   │   │   └── financial_entry.py
│   │   ├── repositories/
│   │   │   ├── base.py            # Escopo obrigatório de tenant
│   │   │   ├── tenant_repository.py
│   │   │   ├── user_repository.py
│   │   │   ├── tutor_repository.py
│   │   │   ├── pet_repository.py
│   │   │   ├── service_repository.py
│   │   │   ├── appointment_repository.py
│   │   │   ├── product_repository.py
│   │   │   ├── stock_movement_repository.py
│   │   │   ├── sale_repository.py
│   │   │   └── financial_repository.py
│   │   ├── services/
│   │   │   ├── auth_service.py
│   │   │   ├── tenant_service.py
│   │   │   ├── user_service.py
│   │   │   ├── tutor_service.py
│   │   │   ├── pet_service.py
│   │   │   ├── catalog_service.py
│   │   │   ├── appointment_service.py
│   │   │   ├── product_service.py
│   │   │   ├── inventory_service.py
│   │   │   ├── sale_service.py
│   │   │   └── financial_service.py
│   │   └── api/
│   │       ├── router.py
│   │       ├── schemas/
│   │       │   ├── common.py
│   │       │   ├── auth.py
│   │       │   ├── tenant.py
│   │       │   ├── user.py
│   │       │   ├── tutor.py
│   │       │   ├── pet.py
│   │       │   ├── service.py
│   │       │   ├── appointment.py
│   │       │   ├── product.py
│   │       │   ├── stock.py
│   │       │   ├── sale.py
│   │       │   └── financial.py
│   │       └── routes/
│   │           ├── health.py
│   │           ├── tenants.py
│   │           ├── auth.py
│   │           ├── users.py
│   │           ├── tutors.py
│   │           ├── pets.py
│   │           ├── services.py
│   │           ├── appointments.py
│   │           ├── products.py
│   │           ├── sales.py
│   │           └── financial.py
│   └── tests/
│       ├── conftest.py            # Migrations, banco de teste, seeds multi-tenant
│       ├── unit/
│       │   ├── test_security.py
│       │   ├── test_money.py
│       │   ├── test_time.py
│       │   └── test_status_rules.py
│       ├── integration/
│       │   ├── test_tenants_auth.py
│       │   ├── test_users.py
│       │   ├── test_tutors_pets.py
│       │   ├── test_services_appointments.py
│       │   ├── test_products_stock.py
│       │   ├── test_sales.py
│       │   ├── test_sale_cancellation.py
│       │   └── test_financial.py
│       └── security/
│           └── test_tenant_isolation.py
└── specs/
    └── 001-petshop-saas-mvp/
```

**Structure Decision**: monorepo simples com um único serviço `backend/` e infraestrutura Docker
Compose na raiz. O pacote `app/` separa `api/` (rotas e schemas Pydantic), `services/` (regras de
negócio e limites transacionais), `repositories/` (acesso a dados com escopo obrigatório de
tenant) e `models/` (mapeamento SQLAlchemy). `core/` concentra configuração, banco, segurança,
dependências de autenticação/tenant/RBAC, erros e utilitários de tempo. `alembic/` versiona todo o
schema e `tests/` segue as suítes unit, integration e security. Não há frontend nem pacotes
adicionais neste MVP.

## Fases 0 e 1: Resumo dos Artefatos

| Artefato | Conteúdo |
|----------|----------|
| [research.md](./research.md) | 17 decisões técnicas (D-001–D-017): stack síncrona, layout, Argon2id/JWT, isolamento, UUID/enums, dinheiro, tempo, soft delete, conflitos de agenda, PDV, cancelamento, financeiro, erros, histórico, testes, containers e versionamento da API; itens adiados documentados |
| [data-model.md](./data-model.md) | 11 tabelas, colunas, constraints, índices, FKs compostas, enumerações, relacionamentos, transições de status, consultas derivadas e plano de migrations Alembic |
| [contracts/api.md](./contracts/api.md) | Regras transversais, envelopes de erro, schemas de recursos, endpoints por domínio, matriz de papéis e política de mudança de contrato |
| [quickstart.md](./quickstart.md) | Pré-requisitos, Docker Compose, migrations, testes e roteiro de validação ponta a ponta por critério de sucesso |

### Decisões centrais para a implementação

- **Autenticação e sessão**: senha com Argon2id via `pwdlib[argon2]`; JWT HS256 assinado com
  `JWT_SECRET` (mínimo 32 bytes), claims `sub`, `tenant_id`, `role`, `iat`, `exp` e `jti`; TTL
  padrão de 60 minutos; sem refresh token. A dependência de autenticação carrega o usuário pelo
  `sub`, confirma `tenant_id`/`role` do token, exige usuário ativo e lê
  `must_change_password` do banco a cada requisição. Reset de senha pelo Admin gera senha
  temporária aleatória, persiste apenas o hash, marca `must_change_password=true` e devolve a
  senha uma única vez. Enquanto a troca estiver pendente, somente `GET /auth/me` e
  `POST /auth/change-password` são permitidos.
- **Isolamento multi-tenant**: todas as tabelas exceto `tenants` têm `tenant_id` e
  `UNIQUE (tenant_id, id)` para FKs compostas `(tenant_id, target_id)`. `BaseRepository` exige
  `tenant_id` em toda leitura/escrita e não expõe busca genérica sem escopo. Serviços recebem o
  contexto autenticado (`tenant_id`, `user_id`, `role`); nenhum `tenant_id` de entrada é aceito.
  Identificador inexistente ou de outro tenant resulta em 404; papel sem permissão resulta em
  403.
- **Transações e concorrência**: services controlam o limite transacional; repositórios nunca
  fazem commit. Cadastro de tenant + Admin é uma transação única. Agendamento adquire
  `SELECT ... FOR UPDATE` na linha do profissional antes de verificar sobreposição e inserir.
  PDV e cancelamento bloqueiam linhas de venda, agendamentos e produtos em ordem determinística
  antes de validar e alterar. Atualizações que podem afetar o último Admin ativo bloqueiam a
  linha do tenant antes de contar Admins ativos. Violações de unicidade/SKU/e-mail e conflitos
  são traduzidas para os códigos de erro documentados sem vazar detalhes do banco.
- **Agenda**: `duration_minutes` é copiado de `estimated_duration_minutes` do serviço no momento
  do agendamento; o preço não é armazenado. Conflito existe quando o mesmo profissional possui
  outro agendamento com status diferente de `cancelado` e intervalos
  `[start_at, start_at + duration_minutes)` se sobrepõem; limites que apenas se tocam não
  conflitam. Transições válidas: `agendado → em_atendimento → concluido`;
  `agendado|em_atendimento → cancelado`; `concluido` e `cancelado` são terminais. Profissional vê
  apenas a própria agenda do dia local no fuso do tenant e só altera os próprios atendimentos; a
  resposta de agenda inclui o resumo de pet, tutor e serviço necessário ao atendimento.
- **PDV e preços**: o cliente envia referências e quantidades; o servidor calcula tudo com
  `Decimal`. Produto exige ser ativo, do tenant, quantidade inteira positiva e estoque
  suficiente; serviço exige agendamento `concluido` do tenant, serviço ativo, não incluído em
  outra venda com status `finalizada`, quantidade 1, e preço unitário vigente no catálogo para o
  porte do pet (mudanças de preço após o agendamento são refletidas). A venda guarda snapshots de
  descrição, preço unitário e subtotal. Na mesma transação: insere venda `finalizada` e itens,
  baixa estoque, cria movimentações `sale_out` e lançamento `revenue`. Qualquer erro faz rollback
  total.
- **Cancelamento**: exclusivo do Admin, integral, via `POST /sales/{id}/cancel`, sem corpo.
  Bloqueia a venda e os produtos, exige status `finalizada`, marca `cancelada` com
  `cancelled_at` e `cancelled_by_user_id`, devolve estoque com movimentações `sale_return` e cria
  um lançamento `reversal` igual ao total da venda. Venda e itens originais permanecem. Segunda
  tentativa retorna `409 SALE_ALREADY_CANCELLED` sem novos efeitos; índice único parcial em
  `(tenant_id, source_sale_id, entry_type)` reforça a unicidade de receita e estorno por venda.
- **Financeiro**: despesas manuais são exclusivas do Admin e imutáveis no MVP (sem edição ou
  exclusão); a data local `YYYY-MM-DD` vira `occurred_at` à meia-noite local no fuso do tenant
  convertida para UTC. O Admin pode consultar lançamentos por período e filtrar por tipo. Resumo
  por período converte datas locais inclusivas para intervalo UTC semiaberto, calcula
  `total_revenue = SUM(revenue) - SUM(reversal)`, `total_expense = SUM(expense)` e
  `balance = total_revenue - total_expense`, retornando strings decimais com duas casas (ou
  `"0.00"` em período vazio) e rejeitando `start_date > end_date` com `422 INVALID_PERIOD`.
- **Soft delete e histórico**: `is_active` em usuários, tutores, pets, serviços e produtos;
  nenhuma rota `DELETE`. Registros inativos não aparecem em listagens padrão nem são aceitos em
  novos agendamentos ou vendas, mas continuam resolvíveis em históricos, detalhes de vendas e
  lançamentos existentes; reativação é permitida pelos papéis autorizados. Históricos de tutor e
  pet derivam de agendamentos e vendas já registrados, sem tabela dedicada.
- **Tempo e dinheiro**: persistência UTC; validação de timezone IANA; entrada de `start_at`
  exige offset; respostas exibem timestamps ISO 8601 com offset do tenant; filtros de dia e
  período usam limites locais convertidos para UTC. Valores monetários trafegam como strings de
  duas casas e nunca como `float`; arredondamento `ROUND_HALF_UP` só quando necessário.
- **Erros e validação**: schemas Pydantic v2 validam formato, tipos, tamanhos, casas decimais,
  timezone e rejeição de campos desconhecidos; services validam regras de negócio e lançam
  `AppError` com status, código estável e mensagem pt-BR. Handler global normaliza erros de
  validação e traduz mensagens, sem stack traces ou detalhes internos. Convenção: 201 em criação,
  200/204 em sucesso, 401 para autenticação/token, 403 para papel ou troca de senha obrigatória,
  404 para recurso fora do tenant, 409 para conflitos de estado/negócio e 422 para validação e
  regras de negócio violadas.
- **Testes e qualidade**: `tests/unit` cobre dinheiro, fuso, hash/token e transições; `tests/integration`
  cobre endpoints + PostgreSQL para auth, CRUD, agenda, estoque, PDV, cancelamento e financeiro;
  `tests/security` percorre a matriz de acesso cruzado por recurso e papel, JWT adulterado/expirado,
  usuário inativo e `PASSWORD_CHANGE_REQUIRED`. Testes de concorrência disparam requisições
  simultâneas para o mesmo profissional e para vendas/cancelamentos duplicados, verificando
  exatamente um sucesso quando exigido. Toda falha de API testada verifica mensagem pt-BR e
  ausência de dados internos/de outro tenant.

## Complexity Tracking

Nenhuma violação identificada no Constitution Check pré-Fase 0 ou na reavaliação pós-Fase 1;
não há complexidade adicional a justificar. Todas as escolhas seguem os princípios I–V e as
restrições adicionais da constituição v2.0.0.
