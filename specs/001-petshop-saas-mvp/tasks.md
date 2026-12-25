# Tasks: petshopSaas MVP

**Input**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/api.md](./contracts/api.md), [quickstart.md](./quickstart.md)

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/api.md` e `.specify/memory/constitution.md` v2.0.0.

**Tests**: Obrigatórios. A constituição exige cobertura de fluxos críticos e isolamento entre tenants; todos os testes de integração e segurança usam `pytest` contra PostgreSQL real (`TEST_DATABASE_URL`), sem SQLite ou mocks de banco. Os testes de cada história devem ser escritos antes da implementação correspondente e falhar até que ela seja concluída.

**Organização**: Tarefas agrupadas por história de usuário para permitir implementação e teste independentes. Setup e Fundação (Fases 1 e 2) precedem todas as histórias.

**Formato**: cada tarefa começa com checkbox, ID sequencial, `[P]` quando paralelizável e `[USn]` nas fases de história, seguidos da descrição com caminhos exatos. Todos os caminhos são relativos à raiz do repositório `petshopSaas/`.

**Convenção de citações de campos**: todas as restrições de coluna, tipos, nulabilidade, defaults, `CHECK`s, FKs compostas, unicidades e índices têm fonte canônica em `data-model.md`. Citações `Entity.field` abaixo apontam para a entidade correspondente nesse arquivo; `StockMovement.*` refere-se à seção "Movimentação de Estoque (Stock Movement)", `SaleItem.*` a "Item de Venda (Sale Item)" e `FinancialEntry.*` a "Lançamento Financeiro (Financial Entry)". Restrições de negócio adicionais vêm de `contracts/api.md` e `research.md` e são referenciadas pelo nome do arquivo.

## Fase 1: Setup (Infraestrutura Compartilhada)

**Propósito**: inicializar o repositório, dependências, containers e estrutura base do backend.

- [X] T001 [P] Criar `.gitignore` (ignorando `.env`, caches, `.venv`, artefatos de teste e segredos) e `.env.example` com placeholders de `DATABASE_URL`, `JWT_SECRET`, `JWT_TTL_MINUTES`, `TZ` e `TEST_DATABASE_URL`, sem segredos reais, na raiz do repositório.
- [X] T002 [P] Criar `docker-compose.yml` na raiz com `db` PostgreSQL 15+ (volume persistente, healthcheck e porta 5432) e `api` construída de `backend/Dockerfile`, dependente de `db` saudável, com porta 8000 e variáveis carregadas de `.env`.
- [X] T003 [P] Criar `backend/Dockerfile` e `backend/.dockerignore` com Python 3.12+, `uv`, instalação das dependências a partir de `pyproject.toml`/`uv.lock`, e comando de inicialização que executa `uv run alembic upgrade head` antes de `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000`.
- [X] T004 [P] Criar `backend/pyproject.toml` com Python 3.12+, dependências de runtime (FastAPI, Uvicorn, Pydantic v2, pydantic-settings, SQLAlchemy 2.0 síncrono, psycopg v3, Alembic, PyJWT, `pwdlib[argon2]`) e desenvolvimento/teste (`pytest`, `httpx`, `ruff`, `mypy`), além de configuração de pytest, ruff e mypy.
- [X] T005 Gerar `backend/uv.lock` executando `uv lock` em `backend/`, garantindo resolução reproduzível das dependências de `backend/pyproject.toml`.
- [X] T006 [P] Configurar Alembic em `backend/alembic.ini`, `backend/alembic/env.py` e `backend/alembic/script.py.mako`, lendo `DATABASE_URL` do ambiente/configuração, usando `target_metadata` dos modelos e criando o diretório `backend/alembic/versions/`.
- [X] T007 [P] Criar a estrutura de pacotes Python com arquivos `__init__.py` em `backend/app/`, `backend/app/core/`, `backend/app/models/`, `backend/app/repositories/`, `backend/app/services/`, `backend/app/api/`, `backend/app/api/schemas/`, `backend/app/api/routes/`, `backend/tests/`, `backend/tests/unit/`, `backend/tests/integration/` e `backend/tests/security/`.

---

## Fase 2: Fundação (Pré-requisitos Bloqueantes)

**Propósito**: infraestrutura compartilhada, modelo de dados completo, migração inicial, autenticação/tenant/RBAC e harness de testes. Nenhuma história pode começar antes desta fase.

**⚠️ CRÍTICO**: todas as histórias dependem desta fase.

### Testes unitários da fundação (escrever primeiro)

- [X] T008 [P] Escrever `backend/tests/unit/test_money.py` para o futuro tipo monetário de `backend/app/api/schemas/common.py`: validação/serialização como string decimal com duas casas, rejeição de `float` e formatos inválidos, valores `0.00`, aritmética com `Decimal` e arredondamento `ROUND_HALF_UP` quando aplicável.
- [X] T009 [P] Escrever `backend/tests/unit/test_time.py` para os futuros utilitários de `backend/app/core/time.py`: normalização UTC, validação de timezone IANA, conversão de dia/período local para intervalo UTC semiaberto (incluindo cruzar a meia-noite local) e renderização ISO 8601 com offset do tenant.
- [X] T010 [P] Escrever `backend/tests/unit/test_security.py` para o futuro `backend/app/core/security.py`: hash/verificação Argon2id, geração de senha temporária com alta entropia e mínimo de 16 caracteres, emissão/validação de JWT HS256 com `sub`, `tenant_id`, `role`, `iat`, `exp`, `jti`, rejeição de token expirado ou adulterado.

### Núcleo e modelos

- [X] T011 [P] Implementar `backend/app/core/config.py` com `Settings` via `pydantic-settings`, lendo `DATABASE_URL`, `JWT_SECRET` (mínimo de 32 bytes validado), `JWT_TTL_MINUTES` (padrão 60), `TEST_DATABASE_URL` e configuração de ambiente; segredos apenas de variáveis de ambiente.
- [X] T012 [P] Implementar `backend/app/core/time.py` com utilitários de UTC, validação de timezone IANA (`ZoneInfo`), conversão de data/dia/período local do tenant para limites UTC semiabertos e formatação de timestamps no offset do tenant.
- [X] T013 [P] Implementar `backend/app/core/errors.py` com `AppError` (status, código estável, mensagem pt-BR, erros de campo opcionais), catálogo de códigos de `contracts/api.md` e handlers globais que traduzem validação Pydantic/FastAPI e erros de integridade para o envelope de erro, sem stack traces ou detalhes internos.
- [X] T014 [P] Implementar `backend/app/core/database.py` com engine SQLAlchemy 2.0 síncrono via `psycopg`, `SessionLocal`, timezone de sessão UTC, dependência de sessão e controle transacional para services (sem commit em repositórios).
- [X] T015 [P] Implementar `backend/app/core/security.py` com Argon2id via `pwdlib[argon2]`, geração de senha temporária forte, emissão e decodificação de JWT HS256 via `PyJWT` com as claims definidas em `research.md` D-003.
- [X] T016 [P] Implementar `backend/app/api/schemas/common.py` com o tipo monetário serializado como string decimal de duas casas (baseado em `Decimal`, sem `float`), envelope genérico de paginação (`items`, `total`, `limit`, `offset`) e utilitários de validação compartilhados.
- [X] T017 [P] Implementar `backend/app/models/enums.py` com `StrEnum`s e valores permitidos de `data-model.md` para perfil, porte, status de agendamento, status de venda, forma de pagamento, tipo de movimentação, tipo de item e tipo de lançamento.
- [X] T018 [P] Implementar `backend/app/models/base.py` com `DeclarativeBase`, convenções de constraint, mixins de PK UUID, `tenant_id`, timestamps UTC e helpers de atualização de `updated_at`.
- [X] T019 [P] Implementar o modelo SQLAlchemy `Tenant` (tabela `tenants`) em `backend/app/models/tenant.py`, com colunas, tipos, nulabilidade, defaults, `CHECK`s e índices de `data-model.md` para `Tenant.id`, `Tenant.name`, `Tenant.timezone`, `Tenant.created_at` e `Tenant.updated_at`.
- [X] T020 [P] Implementar o modelo SQLAlchemy `User` (tabela `users`) em `backend/app/models/user.py`, com colunas, `UNIQUE` global de e-mail, `CHECK` de perfil, índices e FKs de `data-model.md` para `User.id`, `User.tenant_id`, `User.name`, `User.email`, `User.password_hash`, `User.role`, `User.is_active`, `User.must_change_password`, `User.created_at` e `User.updated_at`.
- [X] T021 [P] Implementar o modelo SQLAlchemy `Tutor` (tabela `tutors`) em `backend/app/models/tutor.py`, com colunas, `UNIQUE (tenant_id, id)`, índices e defaults de `data-model.md` para `Tutor.id`, `Tutor.tenant_id`, `Tutor.name`, `Tutor.phone`, `Tutor.email`, `Tutor.notes`, `Tutor.is_active`, `Tutor.created_at` e `Tutor.updated_at`.
- [X] T022 [P] Implementar o modelo SQLAlchemy `Pet` (tabela `pets`) em `backend/app/models/pet.py`, com colunas, `CHECK` de porte/peso, FKs compostas, índices e defaults de `data-model.md` para `Pet.id`, `Pet.tenant_id`, `Pet.tutor_id`, `Pet.name`, `Pet.species`, `Pet.breed`, `Pet.size`, `Pet.birth_date`, `Pet.weight_kg`, `Pet.health_notes`, `Pet.is_active`, `Pet.created_at` e `Pet.updated_at`.
- [X] T023 [P] Implementar o modelo SQLAlchemy `Service` (tabela `services`) em `backend/app/models/service.py`, com colunas, `CHECK`s de duração/preços, índices e defaults de `data-model.md` para `Service.id`, `Service.tenant_id`, `Service.name`, `Service.estimated_duration_minutes`, `Service.price_small`, `Service.price_medium`, `Service.price_large`, `Service.is_active`, `Service.created_at` e `Service.updated_at`.
- [X] T024 [P] Implementar o modelo SQLAlchemy `Appointment` (tabela `appointments`) em `backend/app/models/appointment.py`, com colunas, `CHECK`s de duração/status, FKs compostas, índices e defaults de `data-model.md` para `Appointment.id`, `Appointment.tenant_id`, `Appointment.tutor_id`, `Appointment.pet_id`, `Appointment.service_id`, `Appointment.professional_id`, `Appointment.start_at`, `Appointment.duration_minutes`, `Appointment.status`, `Appointment.notes`, `Appointment.created_at` e `Appointment.updated_at`.
- [X] T025 [P] Implementar o modelo SQLAlchemy `Product` (tabela `products`) em `backend/app/models/product.py`, com colunas, `CHECK`s de preço/estoque, `UNIQUE (tenant_id, sku)`, índices e defaults de `data-model.md` para `Product.id`, `Product.tenant_id`, `Product.name`, `Product.sku`, `Product.category`, `Product.price`, `Product.stock_quantity`, `Product.minimum_stock`, `Product.is_active`, `Product.created_at` e `Product.updated_at`.
- [X] T026 [P] Implementar o modelo SQLAlchemy `StockMovement` (tabela `stock_movements`, entidade "Movimentação de Estoque (Stock Movement)") em `backend/app/models/stock_movement.py`, com colunas, `CHECK`s, FKs compostas e índices de `data-model.md` para `StockMovement.id`, `StockMovement.tenant_id`, `StockMovement.product_id`, `StockMovement.movement_type`, `StockMovement.quantity_delta`, `StockMovement.balance_after`, `StockMovement.reason`, `StockMovement.sale_id`, `StockMovement.created_by_user_id` e `StockMovement.created_at`.
- [X] T027 [P] Implementar os modelos SQLAlchemy `Sale` e `SaleItem` (tabelas `sales` e `sale_items`, entidade "Item de Venda (Sale Item)") em `backend/app/models/sale.py`, com colunas, `CHECK`s condicionais, FKs compostas, `UNIQUE` e índices de `data-model.md` para `Sale.id`, `Sale.tenant_id`, `Sale.tutor_id`, `Sale.pet_id`, `Sale.payment_method`, `Sale.total_amount`, `Sale.status`, `Sale.created_by_user_id`, `Sale.created_at`, `Sale.cancelled_at`, `Sale.cancelled_by_user_id`, `Sale.updated_at`, `SaleItem.id`, `SaleItem.tenant_id`, `SaleItem.sale_id`, `SaleItem.item_type`, `SaleItem.product_id`, `SaleItem.appointment_id`, `SaleItem.description`, `SaleItem.quantity`, `SaleItem.unit_price` e `SaleItem.subtotal`.
- [X] T028 [P] Implementar o modelo SQLAlchemy `FinancialEntry` (tabela `financial_entries`, entidade "Lançamento Financeiro (Financial Entry)") em `backend/app/models/financial_entry.py`, com colunas, `CHECK`s condicionais, índice único parcial `(tenant_id, source_sale_id, entry_type) WHERE source_sale_id IS NOT NULL`, FKs compostas e índices de `data-model.md` para `FinancialEntry.id`, `FinancialEntry.tenant_id`, `FinancialEntry.entry_type`, `FinancialEntry.description`, `FinancialEntry.category`, `FinancialEntry.amount`, `FinancialEntry.occurred_at`, `FinancialEntry.source_sale_id`, `FinancialEntry.created_by_user_id` e `FinancialEntry.created_at`.
- [X] T029 Criar `backend/alembic/versions/0001_initial_schema.py` com a migration inicial que cria, em ordem de dependência, as 11 tabelas e todos os `CHECK`s, FKs compostas, `UNIQUE`s, índice único parcial e índices de `data-model.md`, além do `downgrade` reverso; validar `upgrade`/`downgrade` em PostgreSQL limpo.

### Repositórios, autenticação e aplicação base

- [X] T030 [P] Implementar `backend/app/repositories/base.py` com `BaseRepository` que exige `tenant_id` em toda leitura/escrita e não expõe consultas genéricas sem escopo; métodos de paginação e atualização não fazem commit.
- [X] T031 [P] Implementar `backend/app/repositories/tenant_repository.py` com criação, busca por ID, atualização e bloqueio de linha do tenant (`SELECT ... FOR UPDATE`) para operações sobre o último Admin ativo; não faz commit.
- [X] T032 [P] Implementar a base de `backend/app/repositories/user_repository.py` com leitura de usuário por `(tenant_id, id)` e busca global por e-mail normalizado para login, sem escrita e sem commit.
- [X] T033 Implementar `backend/app/core/dependencies.py` com sessão, `get_current_user` a partir do Bearer JWT (valida `sub`, `tenant_id`, `role`, existência e `is_active` no banco, lendo `must_change_password` do banco a cada requisição), contexto de tenant derivado do usuário autenticado, guarda de papéis (`require_roles`) e bloqueio `403 PASSWORD_CHANGE_REQUIRED` fora de `GET /api/v1/auth/me` e `POST /api/v1/auth/change-password`.
- [X] T034 [P] Implementar `backend/app/api/routes/health.py` com `GET /health` sem autenticação, verificando conectividade básica com o banco e retornando `200 {"status":"ok"}` ou `503`.
- [X] T035 [P] Implementar `backend/app/api/router.py` com o agregador inicial de rotas (`/health` e prefixo `/api/v1`), preparado para receber os routers das histórias.
- [X] T036 Implementar `backend/app/main.py` criando a aplicação FastAPI, registrando handlers globais de erro de `backend/app/core/errors.py`, o router de `backend/app/api/router.py` e configuração de documentação interativa.
- [X] T037 Implementar `backend/tests/conftest.py` com fixture de sessão que executa `alembic upgrade head` em `TEST_DATABASE_URL`, limpeza de tabelas entre testes, seed de dois tenants com usuários de todos os perfis, `TestClient` e helpers de token/JWT para permitir testes independentes por história; testes de concorrência usam sessões/threads próprias e dados commitados.

**Checkpoint**: fundação pronta — modelos, schema, autenticação/tenant/RBAC, health e harness de testes funcionando. As histórias podem começar.

---

## Fase 3: História de Usuário 1 — Cadastro do petshop, acesso e isolamento entre tenants (Prioridade: P1) 🎯 MVP

**Objetivo**: permitir cadastro self-service de tenant + Admin, login JWT, configuração do tenant, gestão de usuários com troca obrigatória de senha e isolamento multi-tenant com RBAC.

**Teste independente**: cadastrar dois petshops, criar usuários de perfis diferentes em cada um e verificar login, permissões, troca de senha e tentativas de acesso cruzado usando os endpoints desta fase.

### Testes da História 1 (escrever primeiro)

- [X] T038 [P] [US1] Escrever `backend/tests/integration/test_tenants_auth.py` cobrindo: `POST /api/v1/tenants/register` atômico (201, e-mail duplicado `409 EMAIL_ALREADY_REGISTERED`, validação 422 sem tenant/Admin parciais, timezone padrão e inválido), login com JWT e claims esperadas, `401 INVALID_CREDENTIALS` genérico para e-mail inexistente/senha incorreta/usuário inativo, `GET /api/v1/auth/me`, troca de senha com política e senha atual, `GET/PATCH /api/v1/tenant`, rejeição de `tenant_id` e campos desconhecidos no corpo, e mensagens pt-BR sem detalhes internos.
- [X] T039 [P] [US1] Escrever `backend/tests/integration/test_users.py` cobrindo: criação/listagem/filtro por `include_inactive`/detalhe/edição/desativação/reativação de usuários, normalização e unicidade global de e-mail, política de senha 8–128, `409 LAST_ADMIN_REQUIRED` ao desativar ou rebaixar o último Admin ativo, `reset-password` devolvendo senha temporária uma única vez, login com `must_change_password=true`, bloqueio das demais rotas até a troca e limpeza do bloqueio após `change-password`, e rejeição de login/token de usuário desativado.
- [X] T040 [P] [US1] Criar `backend/tests/security/test_tenant_isolation.py` com a matriz inicial de segurança: IDs de Tenant/User de outro tenant retornam `404` em detalhe/edição/desativação/reativação/reset, operações administrativas negadas a Atendente/Profissional com `403`, JWT ausente/adulterado/expirado retorna `401`, usuário desativado tem token rejeitado e usuário com troca de senha pendente recebe `403 PASSWORD_CHANGE_REQUIRED` fora das rotas permitidas; deixar o arquivo estruturado para extensões das próximas histórias.

### Implementação da História 1

- [X] T041 [P] [US1] Implementar os schemas Pydantic de tenant em `backend/app/api/schemas/tenant.py` (registro, atualização parcial, resposta `Tenant`, envelope de registro com Admin), com campos extras proibidos, validação de timezone IANA e limites de `contracts/api.md`.
- [X] T042 [P] [US1] Implementar os schemas de autenticação em `backend/app/api/schemas/auth.py` (login, resposta de token, `change-password`) com normalização de e-mail, política de senha e proibição de campos extras como `tenant_id`.
- [X] T043 [P] [US1] Implementar os schemas de usuário em `backend/app/api/schemas/user.py` (criação, atualização parcial, resposta sem `password_hash`, lista paginada, resposta de reset com senha temporária), validando perfil e política de senha.
- [X] T044 [P] [US1] Completar `backend/app/repositories/user_repository.py` com criação, listagem paginada com `include_inactive`, atualização, contagem de Admins ativos do tenant e verificação de e-mail existente; manter escopo obrigatório de tenant e não fazer commit.
- [X] T045 [P] [US1] Implementar `backend/app/services/tenant_service.py` com cadastro atômico de tenant + primeiro Admin (tenant, Admin, hash Argon2id, e-mail normalizado, transação única, rollback total em falha e `409 EMAIL_ALREADY_REGISTERED`) e leitura/edição do tenant com validação de timezone IANA.
- [X] T046 [P] [US1] Implementar `backend/app/services/auth_service.py` com login (busca global por e-mail normalizado, verificação Argon2id, usuário ativo, erro genérico `401 INVALID_CREDENTIALS`, emissão de JWT com `sub`/`tenant_id`/`role`/`iat`/`exp`/`jti`) e troca de senha (confere senha atual, política, senha diferente, novo hash Argon2id e limpeza de `must_change_password`).
- [X] T047 [P] [US1] Implementar `backend/app/services/user_service.py` com CRUD lógico de usuários do tenant, atribuição de perfis, unicidade global de e-mail, bloqueio da linha do tenant via `TenantRepository` antes de qualquer operação que possa reduzir Admins ativos (`409 LAST_ADMIN_REQUIRED`), desativação/reativação e reset de senha pelo Admin com senha temporária devolvida uma única vez, hash persistido e `must_change_password=true`.
- [X] T048 [P] [US1] Implementar `backend/app/api/routes/tenants.py` com `POST /api/v1/tenants/register` (201), `GET /api/v1/tenant` e `PATCH /api/v1/tenant` (somente Admin nas rotas protegidas), delegando toda regra aos services e apenas validando entrada.
- [X] T049 [P] [US1] Implementar `backend/app/api/routes/auth.py` com `POST /api/v1/auth/login`, `GET /api/v1/auth/me` e `POST /api/v1/auth/change-password` (204), aplicando as dependências de autenticação e a exceção de troca obrigatória de senha.
- [X] T050 [P] [US1] Implementar `backend/app/api/routes/users.py` com todos os endpoints de gestão de usuários de `contracts/api.md` (criação, listagem paginada, detalhe, edição, desativação, reativação e reset de senha), todos protegidos para Admin.
- [X] T051 [US1] Registrar os routers de `backend/app/api/routes/tenants.py`, `auth.py` e `users.py` em `backend/app/api/router.py`, verificar que os endpoints novos estão sob `/api/v1` e que a suíte da História 1 passa.

**Checkpoint**: a História 1 deve funcionar isoladamente — cadastro, login, usuários, troca de senha, RBAC e isolamento de identidade verificados.

---

## Fase 4: História de Usuário 2 — Tutores, pets e histórico de relacionamento (Prioridade: P2)

**Objetivo**: permitir a Admin e Atendente cadastrar, editar, buscar, inativar e reativar tutores e pets, além de consultar o histórico cronológico derivado de agendamentos e vendas.

**Teste independente**: cadastrar tutores e pets, buscar por nome/telefone/e-mail, verificar listagens e inativação lógica, e consultar históricos vazio e preenchido com dados de exemplo sem depender das rotas de agenda/PDV.

### Testes da História 2 (escrever primeiro)

- [X] T052 [P] [US2] Escrever `backend/tests/integration/test_tutors_pets.py` cobrindo: CRUD de tutores e pets aninhados, inativação/reativação lógica, busca `q` parcial e case-insensitive em nome/telefone/e-mail, paginação, `include_inactive`, rejeição de pet de outro tutor/tenant no caminho aninhado (`404`), rejeição de `DELETE` (`405`), e histórico de tutor/pet — semeando agendamentos e vendas via ORM — com união ordenada do mais recente, timestamps no fuso do tenant, valores quando conhecidos e referências inativas resolvidas.
- [X] T053 [US2] Estender `backend/tests/security/test_tenant_isolation.py` com casos de tutores e pets: IDs do Tenant B em detalhe/edição/inativação/reativação/histórico e criação de pet em tutor do Tenant B retornam `404`; buscas e listagens do Tenant A não retornam registros do Tenant B; Profissional recebe `403` nas rotas de tutores/pets e Atendente é permitido.

### Implementação da História 2

- [X] T054 [P] [US2] Implementar os schemas de tutor e histórico em `backend/app/api/schemas/tutor.py` (criação, edição parcial, resposta, `HistoryItem` e lista paginada), com campos extras proibidos e tipos de `contracts/api.md`.
- [X] T055 [P] [US2] Implementar os schemas de pet em `backend/app/api/schemas/pet.py` (criação, edição parcial e resposta, incluindo `size`, `birth_date`, `weight_kg`, `health_notes` e `is_active`), com validações e campos extras proibidos.
- [X] T056 [P] [US2] Implementar `backend/app/repositories/tutor_repository.py` com criação, busca por ID, listagem paginada com filtro de ativos, busca `q` com `ILIKE` em nome/telefone/e-mail (sempre escopada ao tenant), atualização, inativação/reativação e consulta de histórico do tutor (agendamentos e vendas diretas ou por itens de serviço), sem commit.
- [X] T057 [P] [US2] Implementar `backend/app/repositories/pet_repository.py` com criação vinculada ao tutor do tenant, busca por ID, listagem paginada por tutor com filtro de ativos, atualização, inativação/reativação e consulta de histórico do pet (agendamentos e vendas diretas ou por itens de serviço), sem commit.
- [X] T058 [P] [US2] Implementar `backend/app/services/tutor_service.py` com regras de cadastro/edição/busca/inativação/reativação de tutores, resolução de referências inativas somente em leitura/histórico e montagem de `HistoryItem` cronológico (mais recente primeiro, timestamps no fuso do tenant, descrição, status e valor de venda ou subtotal de serviço quando registrado, senão nulo).
- [X] T059 [P] [US2] Implementar `backend/app/services/pet_service.py` com regras de cadastro/edição/listagem/inativação/reativação de pets vinculados ao tutor, validação de pertencimento tutor/pet/tenant, bloqueio de uso de pets inativos em novas seleções e montagem do histórico do pet com a mesma semântica cronológica.
- [X] T060 [P] [US2] Implementar `backend/app/api/routes/tutors.py` com todos os endpoints de tutores, pets aninhados e histórico de tutor de `contracts/api.md`, protegidos para Admin e Atendente, delegando regras aos services.
- [X] T061 [P] [US2] Implementar `backend/app/api/routes/pets.py` com detalhe, edição, desativação, reativação e histórico de pet de `contracts/api.md`, protegidos para Admin e Atendente, com resolução de pet de outro tutor/tenant como `404`.
- [X] T062 [US2] Registrar os routers de `backend/app/api/routes/tutors.py` e `pets.py` em `backend/app/api/router.py`, verificar as rotas `/api/v1/tutors*` e `/api/v1/pets*` e executar a suíte da História 2.

**Checkpoint**: a História 2 deve funcionar isoladamente com dados semeados — tutores, pets, busca e histórico verificados.

---

## Fase 5: História de Usuário 3 — Catálogo de serviços e agenda de banho e tosa (Prioridade: P3)

**Objetivo**: manter serviços com preços por porte e permitir agendamento com bloqueio de conflitos, transições de status, filtros de agenda por fuso do tenant e visão restrita do Profissional.

**Teste independente**: cadastrar serviços, criar agendamentos válidos e conflitantes para um profissional, verificar transições de status, filtros por dia/profissional/status e permissões de Admin, Atendente e Profissional usando dados semeados.

### Testes da História 3 (escrever primeiro)

- [X] T063 [P] [US3] Escrever `backend/tests/unit/test_status_rules.py` para a futura função `is_valid_appointment_transition(current, target)` de `backend/app/services/appointment_service.py`, cobrindo todas as transições permitidas (`agendado -> em_atendimento`, `em_atendimento -> concluido`, `agendado|em_atendimento -> cancelado`) e todas as rejeitadas, incluindo estados terminais `concluido`/`cancelado` e saltos de estado.
- [X] T064 [P] [US3] Escrever `backend/tests/integration/test_services_appointments.py` cobrindo: CRUD/inativação/reativação de serviços com preços por porte e duração positiva; permissões Admin/Atendente; criação de agendamento com cópia de `duration_minutes`, validações de referências ativas/tenant, pet do tutor, profissional com papel `professional` e `start_at` com timezone; conflito de sobreposição e limite que apenas toca; mensagem pt-BR de conflito; cancelamento liberando o horário; transições válidas/inválidas (`422 INVALID_STATUS_TRANSITION`); filtros por dia local, profissional e status com virada de meia-noite UTC, ordenação crescente e paginação; agendamentos concorrentes para o mesmo profissional com exatamente um `201` e os demais `409 APPOINTMENT_CONFLICT`; e visão do Profissional restrita aos próprios atendimentos do dia local atual (outra data/profissional `403`, status apenas dos próprios), com resumos de pet, tutor e serviço incluindo referências inativas.
- [X] T065 [US3] Estender `backend/tests/security/test_tenant_isolation.py` com casos de serviços e agendamentos: IDs do Tenant B em detalhe/edição/inativação/reativação de serviço e em detalhe/status de agendamento retornam `404`; listagens/filtros do Tenant A não vazam dados do Tenant B; Atendente não cria/edita serviços (`403`), Profissional não cria/edita serviços nem agenda (`403`) e só altera status de agendamento próprio do mesmo tenant (outro profissional do mesmo tenant `403`).

### Implementação da História 3

- [X] T066 [P] [US3] Implementar os schemas de serviço em `backend/app/api/schemas/service.py` (criação, edição parcial, resposta e lista paginada), validando duração e preços por porte conforme `data-model.md` e rejeitando campos extras.
- [X] T067 [P] [US3] Implementar os schemas de agendamento em `backend/app/api/schemas/appointment.py` (criação, atualização de status, filtros de listagem e resposta com resumos `pet`, `tutor` e `service`), serializando timestamps no fuso do tenant e rejeitando `start_at` sem timezone e campos extras.
- [X] T068 [P] [US3] Implementar `backend/app/repositories/service_repository.py` com criação, busca por ID, listagem paginada com `include_inactive`, atualização, inativação/reativação e leitura de serviço ativo/inativo, sempre com escopo de tenant e sem commit.
- [X] T069 [P] [US3] Implementar `backend/app/repositories/appointment_repository.py` com criação, busca por ID com resumos de pet/tutor/serviço (inclusive inativos), bloqueio da linha do profissional (`SELECT ... FOR UPDATE`) antes de checar sobreposição, consulta de sobreposição para status diferente de `cancelado` no intervalo `[start_at, start_at + duration_minutes)`, listagem filtrada por intervalo UTC/profissional/status com paginação e ordenação crescente, e bloqueio/atualização de agendamento; sem commit.
- [X] T070 [P] [US3] Implementar `backend/app/services/catalog_service.py` com CRUD lógico de serviços, validação de duração/preços, restrição de `include_inactive=true` ao Admin, verificação de serviço ativo e mapeamento de conflitos/erros de validação para códigos de `contracts/api.md`.
- [X] T071 [US3] Implementar `backend/app/services/appointment_service.py` com: validações de referências ativas do tenant, pertencimento pet/tutor e papel do profissional; cópia de `estimated_duration_minutes` para `duration_minutes`; transação de criação que bloqueia o profissional antes de verificar sobreposição e inserir, retornando `409 APPOINTMENT_CONFLICT` com mensagem pt-BR identificando profissional e horário; `is_valid_appointment_transition` e transições de status com `422 INVALID_STATUS_TRANSITION`; cancelamento liberando o horário; listagem por dia local no fuso do tenant (padrão hoje), profissional e status, com restrição do Profissional aos próprios atendimentos do dia atual; leitura por ID com RBAC de profissional; resposta com resumos; sem reagendamento.
- [X] T072 [P] [US3] Implementar `backend/app/api/routes/services.py` com os endpoints de catálogo de serviços de `contracts/api.md` (Admin para escrita, Admin/Atendente para leitura), com `include_inactive` sujeito ao papel e delegação aos services.
- [X] T073 [P] [US3] Implementar `backend/app/api/routes/appointments.py` com `POST /api/v1/appointments`, `GET /api/v1/appointments`, `GET /api/v1/appointments/{appointment_id}` e `PATCH /api/v1/appointments/{appointment_id}/status`, aplicando guardas de papel e delegando as regras a `appointment_service`.
- [X] T074 [US3] Registrar os routers de `backend/app/api/routes/services.py` e `appointments.py` em `backend/app/api/router.py`, conferir as rotas `/api/v1/services*` e `/api/v1/appointments*` e executar as suítes unitária e de integração da História 3.

**Checkpoint**: a História 3 deve funcionar isoladamente com dados semeados — catálogo, agenda, conflitos, concorrência, status e RBAC do Profissional verificados.

---

## Fase 6: História de Usuário 4 — Produtos, estoque e PDV simples (Prioridade: P4)

**Objetivo**: manter produtos e estoque, registrar movimentações manuais, finalizar vendas atômicas com produtos e serviços concluídos e permitir que somente o Admin cancele integralmente vendas com devolução de estoque e estorno.

**Teste independente**: cadastrar produtos, movimentar estoque, finalizar vendas com produtos/serviços concluídos, validar preços vigentes e estoque, e cancelar vendas com estorno, usando dados semeados e endpoints desta fase.

### Testes da História 4 (escrever primeiro)

- [X] T075 [P] [US4] Escrever `backend/tests/integration/test_products_stock.py` cobrindo: CRUD/inativação/reativação de produtos (somente Admin), SKU único por tenant permitindo o mesmo SKU em outro tenant, preço/estoque mínimo válidos, `low_stock` por `stock_quantity <= minimum_stock`, `stock_quantity` inicial apenas na criação e imutável em `PATCH`, `include_inactive` restrito ao Admin, movimentações manuais `entry`/`adjustment` com motivo obrigatório, delta positivo/não zero, saldo resultante (`balance_after`), rejeição de ajuste que deixaria estoque negativo (`422 INSUFFICIENT_STOCK` sem alterar estoque/movimentação), produto inativo rejeitado em nova movimentação (`422 INACTIVE_REFERENCE`), listagem de movimentações mais recentes primeiro, paginação e `DELETE` retornando `405`.
- [X] T076 [P] [US4] Escrever `backend/tests/integration/test_sales.py` cobrindo: venda de produto + serviço concluído com total decimal exato; preço do produto e do serviço pelo catálogo vigente para o porte do pet (small/medium/large) após alteração de preço posterior ao agendamento; formas `cash`, `pix`, `debit_card` e `credit_card`; snapshots de descrição/preço unitário/subtotal; baixa de estoque e `sale_out`; receita `revenue` igual ao total; venda de total zero com receita `0.00`; regras de cabeçalho tutor/pet (pet exige tutor, pertence ao tutor, coerente com todos os agendamentos de serviço, cabeçalho nulo permitido para serviços de pares tutor/pet diferentes) e herança por item; rejeições `422` para venda vazia, quantidade inválida, agendamento não concluído, serviço já vendido em venda `finalizada` (`SERVICE_ALREADY_SOLD`), serviço/produto/tutor/pet/profissional inativo, estoque insuficiente, referências duplicadas na mesma venda, quantidade de serviço diferente de 1 e preço/total enviados pelo cliente; venda cancelada não bloqueia nova venda do mesmo serviço; referências de outro tenant retornam `404`; falha em qualquer etapa faz rollback total (sem estoque, movimentação, venda, item ou receita parciais); concorrência: duas vendas simultâneas do mesmo agendamento e duas vendas disputando estoque limitado, sem duplicidade nem saldo negativo.
- [X] T077 [P] [US4] Escrever `backend/tests/integration/test_sale_cancellation.py` cobrindo: cancelamento integral por Admin (`200`, status `cancelada`, `cancelled_at` e `cancelled_by_user_id`, itens originais preservados), devolução de estoque de cada produto com movimentação `sale_return` de delta positivo, lançamento `reversal` de valor igual ao total vinculado à venda original, segundo cancelamento e cancelamentos concorrentes (`409 SALE_ALREADY_CANCELLED` sem novas movimentações/estornos), cancelamento por Atendente/Profissional negado (`403`), corpo/opção de cancelamento parcial rejeitado e venda de outro tenant/inexistente `404`.
- [X] T078 [US4] Estender `backend/tests/security/test_tenant_isolation.py` com produtos, estoque, vendas e cancelamento: IDs do Tenant B em produto/movimentações/venda/cancelamento retornam `404`; listagens e filtros não vazam dados do Tenant B; Atendente não cria/edita/inativa/reativa produtos, não acessa movimentações de estoque e não cancela venda (`403`); Profissional não acessa produtos, estoque, PDV ou cancelamento (`403`).

### Implementação da História 4

- [X] T079 [P] [US4] Implementar os schemas de produto em `backend/app/api/schemas/product.py` (criação, edição parcial, resposta com `low_stock`, lista paginada), com validações de preço/estoque e proibição de alterar `stock_quantity` via edição.
- [X] T080 [P] [US4] Implementar os schemas de estoque em `backend/app/api/schemas/stock.py` (movimentações manuais `entry`/`adjustment`, resposta de `StockMovement` e lista paginada), com `movement_type` restrito aos tipos manuais, quantidade inteira, motivo e proibição de campos extras.
- [X] T081 [P] [US4] Implementar os schemas de venda em `backend/app/api/schemas/sale.py` (criação com itens de produto/serviço, resposta `Sale` com itens e lista paginada quando aplicável), com validação de forma de pagamento, quantidades, quantidade 1 para serviço, tutor/pet e proibição de preços/totais/`tenant_id` enviados pelo cliente.
- [X] T082 [P] [US4] Implementar `backend/app/repositories/product_repository.py` com criação, busca por ID, listagem paginada com `include_inactive`, atualização, inativação/reativação, verificação de SKU único por tenant, bloqueio de produtos em ordem determinística de ID (`SELECT ... FOR UPDATE`) e atualização de saldo de estoque; sempre com escopo de tenant e sem commit.
- [X] T083 [P] [US4] Implementar `backend/app/repositories/stock_movement_repository.py` com criação de movimentações e listagem paginada por produto em ordem mais recente, escopada ao tenant e sem commit.
- [X] T084 [P] [US4] Implementar `backend/app/repositories/sale_repository.py` com criação de venda e itens, busca de venda com itens, bloqueio de venda (`SELECT ... FOR UPDATE`), atualização de status/dados de cancelamento e verificação de agendamento já incluído em item de venda com status `finalizada`; sempre escopado ao tenant e sem commit.
- [X] T085 [P] [US4] Criar `backend/app/repositories/financial_repository.py` com os métodos mínimos de inserção de lançamento e busca de lançamento por venda/tipo, com escopo de tenant e sem commit, usados pela finalização e pelo cancelamento de venda.
- [X] T086 [P] [US4] Implementar `backend/app/services/product_service.py` com CRUD lógico de produtos, validação de preço/estoque mínimo, SKU único por tenant (`409 SKU_ALREADY_EXISTS`), cálculo de `low_stock`, bloqueio de alteração direta de estoque, restrição de `include_inactive` ao Admin e validação de produto ativo.
- [X] T087 [P] [US4] Implementar `backend/app/services/inventory_service.py` com registro transacional de movimentações manuais `entry`/`adjustment`: bloqueia a linha do produto, exige produto ativo do tenant, valida delta/motivo, rejeita saldo negativo com `422 INSUFFICIENT_STOCK` sem qualquer gravação, atualiza `stock_quantity`, grava `StockMovement` com `balance_after`, motivo e `created_by_user_id`, e lista o histórico do produto; não gera lançamento financeiro.
- [X] T088 [US4] Implementar `backend/app/services/sale_service.py` com a transação atômica de finalização do PDV e a transação de cancelamento integral: valida referências do tenant e atividades, aplica regras de cabeçalho/herança tutor/pet e itens; bloqueia produtos e agendamentos em ordem determinística de ID; valida agendamento `concluido`, serviço ativo, agendamentos ainda não vendidos em venda `finalizada` (venda `cancelada` não bloqueia), quantidades e estoque; calcula preços vigentes do catálogo para produto e para o porte do pet, subtotais e total com `Decimal`; persiste venda `finalizada`, itens com snapshots, baixa de estoque, movimentações `sale_out` e receita `revenue` (inclusive `0.00` quando total zero) com commit único e rollback total em erro; no cancelamento, exclusivo do Admin também no service, bloqueia venda e produtos, exige `finalizada`, retorna `409 SALE_ALREADY_CANCELLED` para repetição/concorrência sem novos efeitos, grava status/cancelamento, devolve estoque com `sale_return`, cria `reversal` de valor igual ao total vinculado à venda original e preserva venda/itens.
- [X] T089 [P] [US4] Implementar `backend/app/api/routes/products.py` com endpoints de produtos, inativação/reativação, criação e listagem paginada de movimentações de estoque de `contracts/api.md`, aplicando RBAC (Admin para escrita e todas as rotas de estoque; Admin e Atendente somente para leitura de produtos) e delegando aos services.
- [X] T090 [P] [US4] Implementar `backend/app/api/routes/sales.py` com `POST /api/v1/sales`, `GET /api/v1/sales/{sale_id}` e `POST /api/v1/sales/{sale_id}/cancel`, aplicando Admin/Atendente no PDV, somente Admin no cancelamento e delegando a `sale_service`.
- [X] T091 [US4] Registrar os routers de `backend/app/api/routes/products.py` e `sales.py` em `backend/app/api/router.py`, conferir as rotas `/api/v1/products*` e `/api/v1/sales*` e executar as suítes da História 4.

**Checkpoint**: a História 4 deve funcionar isoladamente com dados semeados — catálogo de produtos, estoque, PDV, preços vigentes, atomicidade, concorrência e cancelamento verificados.

---

## Fase 7: História de Usuário 5 — Financeiro básico do petshop (Prioridade: P5)

**Objetivo**: permitir ao Admin cadastrar despesas manuais imutáveis, consultar lançamentos por período/tipo e obter resumo financeiro por período local com receitas líquidas de estornos, despesas e saldo.

**Teste independente**: com vendas/receitas/estornos semeados e endpoints de despesa, listar lançamentos e conferir resumos de período vazio e preenchido, incluindo fronteiras de fuso e período inválido.

### Testes da História 5 (escrever primeiro)

- [X] T092 [P] [US5] Escrever `backend/tests/integration/test_financial.py` cobrindo: cadastro de despesa com descrição, categoria, valor decimal positivo com duas casas e data local (persistindo `occurred_at` à meia-noite local do tenant em UTC); rejeições de valor zero/negativo/mais de duas casas, campos ausentes e datas inválidas; imutabilidade de despesas manuais (sem `PATCH`/`DELETE` em `/api/v1/financial/expenses`, retornando `405`); `GET /api/v1/financial/entries` com período local inclusivo, filtro opcional por `entry_type`, paginação e ordem mais recente; `GET /api/v1/financial/summary` com `total_revenue = SUM(revenue) - SUM(reversal)`, `total_expense = SUM(expense)`, `balance`, strings com duas casas, período vazio `"0.00"`, venda cancelada contribuindo com zero líquido, fronteiras de meia-noite local cruzando UTC, `422 INVALID_PERIOD` quando `start_date > end_date` e acesso negado a não Admin (`403`).
- [X] T093 [US5] Estender `backend/tests/security/test_tenant_isolation.py` com o domínio financeiro: Atendente e Profissional recebem `403` em despesas, listagem de lançamentos e resumo; o Admin do Tenant A vê apenas lançamentos e totais do Tenant A, sem dados do Tenant B em listagens, filtros ou resumo, em qualquer combinação de período.

### Implementação da História 5

- [X] T094 [P] [US5] Implementar os schemas financeiros em `backend/app/api/schemas/financial.py` (criação de despesa, resposta `FinancialEntry`, filtros de listagem e resposta de resumo), validando valor monetário decimal positivo de duas casas para despesa, formato de datas e campos extras proibidos.
- [X] T095 [US5] Estender `backend/app/repositories/financial_repository.py` com inserção de despesa, listagem paginada de lançamentos do tenant por intervalo UTC e filtro opcional de tipo (ordem `occurred_at`/`created_at` decrescente) e somas por tipo no intervalo com `COALESCE`/`Decimal`; métodos escopados ao tenant e sem commit.
- [X] T096 [US5] Implementar `backend/app/services/financial_service.py` com cadastro de despesa exclusivo do Admin, conversão de data local para `occurred_at` UTC à meia-noite local, listagem de lançamentos por período local/tipo, validação `422 INVALID_PERIOD` quando `start_date > end_date`, e resumo por período local convertido em intervalo UTC semiaberto com `total_revenue = SUM(revenue) - SUM(reversal)`, `total_expense = SUM(expense)`, `balance = total_revenue - total_expense` e strings decimais de duas casas (`"0.00"` em período vazio).
- [X] T097 [US5] Implementar `backend/app/api/routes/financial.py` com `POST /api/v1/financial/expenses` (201), `GET /api/v1/financial/entries` e `GET /api/v1/financial/summary` (200), todos protegidos para Admin, delegando regras a `financial_service`.
- [X] T098 [US5] Registrar o router de `backend/app/api/routes/financial.py` em `backend/app/api/router.py`, conferir as rotas `/api/v1/financial*` e executar a suíte da História 5.

**Checkpoint**: todas as histórias devem estar funcionais e independentes — financeiro confere com receitas líquidas de estornos e despesas no período local.

---

## Fase 8: Polimento e Preocupações Transversais

**Propósito**: validação final de documentação, qualidade, testes completos e roteiro ponta a ponta.

- [ ] T099 [P] Revisar e alinhar a documentação em pt-BR (`specs/001-petshop-saas-mvp/quickstart.md`, `specs/001-petshop-saas-mvp/contracts/api.md` e `specs/001-petshop-saas-mvp/data-model.md`) com os nomes finais de comandos, rotas, schemas e códigos de erro implementados, atualizando os arquivos se houver divergência de contrato.
- [ ] T100 Executar a validação de qualidade em `backend/` com `uv run ruff check app tests`, `uv run mypy app` e `uv run pytest` contra PostgreSQL real via `TEST_DATABASE_URL`; corrigir falhas de lint, tipagem, testes ou contrato nos arquivos de `backend/app/` e `backend/tests/` até todas as suítes `unit`, `integration` e `security` passarem, sem `float` para dinheiro e sem stack traces nas respostas.
- [ ] T101 Executar o roteiro ponta a ponta de `specs/001-petshop-saas-mvp/quickstart.md` com `docker compose up --build -d` e os cenários das cinco histórias; confirmar `/health`, migrations Alembic, isolamento entre dois tenants, concorrência de agenda/PDV/cancelamento, cálculos financeiros e mensagens pt-BR; corrigir divergências em `docker-compose.yml`, `backend/app/`, `backend/tests/` ou documentação e repetir a validação até o roteiro passar por completo.

---

## Dependências e Ordem de Execução

### Dependências de fases

- **Setup (Fase 1)**: sem dependências; pode começar imediatamente.
- **Fundação (Fase 2)**: depende da Fase 1 e bloqueia todas as histórias (`T008`–`T037`, incluindo modelos, migration, autenticação/tenant/RBAC e harness).
- **Histórias (Fases 3–7)**: todas dependem da Fase 2.
  - **US1 (P1)**: `T038`–`T051`; pode começar após a Fundação.
  - **US2 (P2)**: `T052`–`T062`; pode começar após a Fundação com dados semeados via ORM/JWT helper.
  - **US3 (P3)**: `T063`–`T074`; pode começar após a Fundação com dados semeados; em execução normal integra-se às rotas de US1/US2.
  - **US4 (P4)**: `T075`–`T091`; pode ser desenvolvida após a Fundação contra os modelos, mas recomenda-se concluir US3 antes para validar a integração de preços/agendamentos.
  - **US5 (P5)**: `T092`–`T098`; depende conceitualmente de US4 para receitas/estornos, podendo começar após a Fundação para despesas/listagem.
- **Polimento (Fase 8)**: depende de todas as histórias desejadas (`T099`–`T101`).

### Dependências internas por história

- Testes de cada história (`T038`–`T040`, `T052`–`T053`, `T063`–`T065`, `T075`–`T078`, `T092`–`T093`) devem ser escritos primeiro e falhar antes da implementação correspondente.
- Schemas → repositórios → services → rotas → registro no router (`backend/app/api/router.py`).
- Em US4, a finalização de venda depende de produtos, agendamentos e serviços concluídos; o cancelamento depende da venda persistida e gera movimentações/estorno na mesma transação.
- Em US5, a listagem/resumo depende dos lançamentos gerados em US4 e das despesas manuais.

### Dependências entre histórias

- US1 fornece identidade, JWT, RBAC e contexto de tenant usados por todas as demais.
- US2 fornece tutores/pets e histórico usados por agenda e PDV.
- US3 fornece catálogo de serviços e agendamentos `concluido` usados pelo PDV.
- US4 alimenta o financeiro com receitas e estornos usados por US5.

---

## Oportunidades de Paralelismo

- **Setup**: `T001`, `T002`, `T003`, `T004`, `T006` e `T007` são independentes entre si; `T005` depende de `T004`.
- **Fundação**: testes unitários `T008`–`T010` em paralelo; utilitários/core `T011`–`T018` em paralelo; modelos `T019`–`T028` em paralelo após `T018`; repositórios base/tenant/user `T030`–`T032` em paralelo antes das dependências `T033`.
- **US1**: `T038`–`T040` em paralelo; `T041`–`T044` em paralelo; `T045`–`T047` em paralelo; `T048`–`T050` em paralelo.
- **US2**: `T052`–`T055` em paralelo (testes e schemas); `T056`–`T057` em paralelo; `T058`–`T059` em paralelo; `T060`–`T061` em paralelo.
- **US3**: `T063`–`T066` em paralelo; `T067`–`T069` em paralelo; `T070`–`T071` em paralelo; `T072`–`T073` em paralelo.
- **US4**: `T075`–`T081` em paralelo; `T082`–`T086` em paralelo; `T087`–`T088` em paralelo; `T089`–`T090` em paralelo.
- **US5**: `T092`–`T095` em paralelo; `T096` depende de `T094`/`T095`; `T097` depende de `T096`.
- **Equipe**: após a Fundação, US1, US2 e US3 podem ser trabalhadas por pessoas diferentes usando fixtures/JWT helpers; US4 e US5 devem ser integradas em seguida.

---

## Estratégia de Implementação

### MVP primeiro (somente US1)

1. Concluir Fase 1 (Setup) e Fase 2 (Fundação).
2. Implementar US1 (`T038`–`T051`) com testes primeiro.
3. **PARAR e VALIDAR**: executar testes da US1 e demonstrar cadastro de dois tenants, login, gestão de usuários, troca de senha, perfis e isolamento entre tenants.
4. Implantar/demonstrar o MVP se estiver pronto.

### Entrega incremental

1. Setup + Fundação → base pronta.
2. US1 → testar isoladamente → demonstrar (MVP).
3. US2 → testar isoladamente → demonstrar.
4. US3 → testar isoladamente → demonstrar.
5. US4 → testar isoladamente → demonstrar.
6. US5 → testar isoladamente → demonstrar.
7. Fase 8 → qualidade, quickstart e validação final.

Cada história agrega valor sem quebrar as anteriores; os checkpoints de cada fase devem ser validados antes de avançar.

### Estratégia para equipe paralela

1. Equipe conclui Setup + Fundação junta.
2. Após a Fundação, dividir US1, US2 e US3 entre desenvolvedores.
3. Integrar US4 e US5 na ordem de prioridade, usando os contratos e o modelo como fonte canônica.
4. Reservar a Fase 8 para uma pessoa ou rodada conjunta após todas as histórias.

---

## Notas

- `[P]` indica tarefas em arquivos diferentes e sem dependência de tarefa incompleta; não marque como `[P]` tarefas que editam o mesmo arquivo ou o router compartilhado.
- Testes de integração/segurança usam PostgreSQL real e migrations Alembic; nunca SQLite ou mocks de banco.
- Cada tarefa de teste de história é escrita antes da implementação e deve falhar até a implementação correspondente.
- Citações `Entity.field` em `data-model.md` são a fonte canônica de colunas e restrições; `contracts/api.md` é a fonte canônica de rotas, status HTTP, códigos de erro e formatos de resposta.
- Nenhum código-fonte de aplicação ou teste foi criado nesta etapa; a implementação começa após a aprovação deste `tasks.md`.
- Commits devem ser feitos após cada tarefa ou grupo lógico, mantendo `specs/001-petshop-saas-mvp/` atualizado quando um contrato mudar.
