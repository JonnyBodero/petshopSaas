# Fase 1 — Modelo de Dados: petshopSaas MVP

**Feature**: `001-petshop-saas-mvp`
**Data**: 2026-12-25
**Fonte**: `specs/001-petshop-saas-mvp/spec.md`, `research.md` e `.specify/memory/constitution.md`

## Convenções de modelagem

- **Banco**: PostgreSQL 15+; toda mudança de schema é entregue por migration Alembic.
- **Chaves primárias**: `id UUID PRIMARY KEY`, gerado pela aplicação (`uuid4`).
- **Escopo por tenant**: toda tabela exceto `tenants` tem `tenant_id UUID NOT NULL`
  referenciando `tenants(id) ON DELETE RESTRICT`. Toda tabela do tenant possui restrição única em
  `(tenant_id, id)` para permitir chaves estrangeiras compostas `(tenant_id, target_id)`, evitando
  referências a registros de outro tenant. `tenant_id` é sempre derivado do contexto autenticado,
  nunca confiado a entrada da requisição.
- **Timestamps**: `created_at` e `updated_at` são `TIMESTAMPTZ NOT NULL DEFAULT now()`,
  armazenados em UTC. A timezone da sessão da aplicação é UTC. Operações de atualização definem
  `updated_at` via ORM/serviço; `created_at` é imutável.
- **Valores monetários**: todas as colunas monetárias são `NUMERIC(12,2) NOT NULL` com
  `CHECK (valor >= 0)` quando aplicável. Nunca usar ponto flutuante. A API serializa dinheiro
  como string decimal com duas casas.
- **Enumerações**: armazenadas como `VARCHAR` com restrições `CHECK` no banco e `StrEnum` em
  Python. Status de agendamento e venda usam exatamente os tokens da especificação.
- **Soft delete**: `is_active BOOLEAN NOT NULL DEFAULT TRUE` em `users`, `tutors`, `pets`,
  `services` e `products`. Nenhuma exclusão física é exposta; registros inativos permanecem
  referenciados pelo histórico.
- **Ações de FK**: todas as FKs de domínio/tenant usam `ON DELETE RESTRICT`; sem exclusão em
  cascata.
- **Indexação**: índices de tenant começam por `tenant_id`; colunas seguintes seguem filtros,
  ordenação e buscas.

## Enumerações

| Enumeração | Valores permitidos | Uso |
|------------|--------------------|-----|
| Perfil de usuário | `admin`, `attendant`, `professional` | `users.role` |
| Porte do pet | `small`, `medium`, `large` | `pets.size`; seleciona coluna de preço do serviço |
| Status do agendamento | `agendado`, `em_atendimento`, `concluido`, `cancelado` | `appointments.status` (tokens exatos da especificação) |
| Tipo de movimentação de estoque | `entry`, `adjustment`, `sale_out`, `sale_return` | `stock_movements.movement_type` |
| Status da venda | `finalizada`, `cancelada` | `sales.status` (tokens exatos da especificação) |
| Forma de pagamento | `cash`, `pix`, `debit_card`, `credit_card` | `sales.payment_method` |
| Tipo de item de venda | `product`, `service` | `sale_items.item_type` |
| Tipo de lançamento financeiro | `revenue`, `reversal`, `expense` | `financial_entries.entry_type` |

Rótulos de exibição/documentação em pt-BR (ex.: `cash` = "dinheiro", `debit_card` = "cartão de
débito"). Os contratos da API usam os valores em inglês acima, exceto onde a especificação define
tokens exatos.

## Entidades

### Tenant

Tabela: `tenants`

| Coluna | Tipo | Restrições / observações |
|--------|------|---------------------------|
| `id` | `UUID` | PK |
| `name` | `VARCHAR(150)` | NOT NULL, não vazio |
| `timezone` | `VARCHAR(64)` | NOT NULL, padrão `'America/Sao_Paulo'`; validado como timezone IANA |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, padrão now(), UTC |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL, padrão now(), UTC |

Relacionamentos: um tenant possui muitos usuários, tutores, pets, serviços, agendamentos,
produtos, movimentações de estoque, vendas, itens de venda e lançamentos financeiros.

Validação: o cadastro de tenant (`POST /api/v1/tenants/register`) cria tenant e primeiro usuário
Admin atomicamente; entrada inválida não cria nenhum dos dois.

### Usuário (User)

Tabela: `users`

| Coluna | Tipo | Restrições / observações |
|--------|------|---------------------------|
| `id` | `UUID` | PK |
| `tenant_id` | `UUID` | NOT NULL, FK -> `tenants.id` |
| `name` | `VARCHAR(150)` | NOT NULL, não vazio |
| `email` | `VARCHAR(255)` | NOT NULL, armazenado em minúsculas, **único globalmente** |
| `password_hash` | `VARCHAR(255)` | NOT NULL, somente hash Argon2id |
| `role` | `VARCHAR(20)` | NOT NULL, CHECK em (`admin`, `attendant`, `professional`) |
| `is_active` | `BOOLEAN` | NOT NULL, padrão TRUE |
| `must_change_password` | `BOOLEAN` | NOT NULL, padrão FALSE; TRUE após reset pelo Admin |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, UTC |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL, UTC |

Constraints / índices:
- `UNIQUE (email)` global.
- `UNIQUE (tenant_id, id)` para FKs compostas.
- Índice `(tenant_id, role, is_active)`.

Invariantes:
- Cada usuário pertence a exatamente um tenant; perfil é um dos três fixos.
- E-mail de login é único globalmente e normalizado para minúsculas.
- Reset pelo Admin gera senha temporária, armazena só o hash e marca
  `must_change_password = TRUE`. Enquanto TRUE, somente troca de senha e identidade são
  permitidas.
- O tenant mantém sempre ao menos um usuário `admin` ativo. Desativação, mudança de perfil ou
  qualquer atualização que deixe zero Admins ativos é rejeitada.

### Tutor

Tabela: `tutors`

| Coluna | Tipo | Restrições / observações |
|--------|------|---------------------------|
| `id` | `UUID` | PK |
| `tenant_id` | `UUID` | NOT NULL, FK -> `tenants.id` |
| `name` | `VARCHAR(150)` | NOT NULL, não vazio |
| `phone` | `VARCHAR(30)` | NULL (telefone/WhatsApp) |
| `email` | `VARCHAR(255)` | NULL (e-mail de contato; não único) |
| `notes` | `TEXT` | NULL |
| `is_active` | `BOOLEAN` | NOT NULL, padrão TRUE |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, UTC |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL, UTC |

Constraints / índices:
- `UNIQUE (tenant_id, id)`.
- Índices `(tenant_id, is_active)` e `(tenant_id, name)`.
- Soft delete: somente inativação/reativação; referências históricas permanecem válidas.

### Pet

Tabela: `pets`

| Coluna | Tipo | Restrições / observações |
|--------|------|---------------------------|
| `id` | `UUID` | PK |
| `tenant_id` | `UUID` | NOT NULL, FK -> `tenants.id` |
| `tutor_id` | `UUID` | NOT NULL, FK composta `(tenant_id, tutor_id)` -> `tutors(tenant_id, id)` |
| `name` | `VARCHAR(120)` | NOT NULL, não vazio |
| `species` | `VARCHAR(60)` | NOT NULL |
| `breed` | `VARCHAR(80)` | NULL |
| `size` | `VARCHAR(10)` | NOT NULL, CHECK em (`small`, `medium`, `large`) |
| `birth_date` | `DATE` | NULL (data aproximada) |
| `weight_kg` | `NUMERIC(6,2)` | NULL, CHECK >= 0 |
| `health_notes` | `TEXT` | NULL (saúde, alergias, comportamento) |
| `is_active` | `BOOLEAN` | NOT NULL, padrão TRUE |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, UTC |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL, UTC |

Constraints / índices:
- `UNIQUE (tenant_id, id)`; opcionalmente `UNIQUE (tenant_id, id, tutor_id)` para apoiar
  verificação composta de que o pet pertence ao tutor do agendamento.
- Índice `(tenant_id, tutor_id, is_active)`.
- Um tutor pode ter vários pets; cada pet pertence a exatamente um tutor e um tenant.

### Serviço (Service)

Tabela: `services`

| Coluna | Tipo | Restrições / observações |
|--------|------|---------------------------|
| `id` | `UUID` | PK |
| `tenant_id` | `UUID` | NOT NULL, FK -> `tenants.id` |
| `name` | `VARCHAR(120)` | NOT NULL, não vazio |
| `estimated_duration_minutes` | `INTEGER` | NOT NULL, CHECK > 0 |
| `price_small` | `NUMERIC(12,2)` | NOT NULL, CHECK >= 0 |
| `price_medium` | `NUMERIC(12,2)` | NOT NULL, CHECK >= 0 |
| `price_large` | `NUMERIC(12,2)` | NOT NULL, CHECK >= 0 |
| `is_active` | `BOOLEAN` | NOT NULL, padrão TRUE |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, UTC |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL, UTC |

Constraints / índices:
- `UNIQUE (tenant_id, id)`.
- Índice `(tenant_id, is_active)`.
- O preço usado na venda é selecionado entre `price_small` / `price_medium` / `price_large`
  conforme o porte do pet no momento da finalização da venda. Preços não são armazenados em
  agendamentos.

### Agendamento (Appointment)

Tabela: `appointments`

| Coluna | Tipo | Restrições / observações |
|--------|------|---------------------------|
| `id` | `UUID` | PK |
| `tenant_id` | `UUID` | NOT NULL, FK -> `tenants.id` |
| `tutor_id` | `UUID` | NOT NULL, FK composta `(tenant_id, tutor_id)` -> `tutors(tenant_id, id)` |
| `pet_id` | `UUID` | NOT NULL, FK composta `(tenant_id, pet_id)` -> `pets(tenant_id, id)`; service valida que o pet pertence ao tutor |
| `service_id` | `UUID` | NOT NULL, FK composta `(tenant_id, service_id)` -> `services(tenant_id, id)` |
| `professional_id` | `UUID` | NOT NULL, FK composta `(tenant_id, professional_id)` -> `users(tenant_id, id)`; service valida perfil `professional` e usuário ativo |
| `start_at` | `TIMESTAMPTZ` | NOT NULL, UTC; entrada com timezone obrigatório |
| `duration_minutes` | `INTEGER` | NOT NULL, CHECK > 0; snapshot da duração do serviço no agendamento |
| `status` | `VARCHAR(20)` | NOT NULL, padrão `agendado`; CHECK em (`agendado`, `em_atendimento`, `concluido`, `cancelado`) |
| `notes` | `TEXT` | NULL |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, UTC |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL, UTC |

Constraints / índices:
- `UNIQUE (tenant_id, id)`.
- Índice `(tenant_id, professional_id, start_at)` para conflitos e filtro de agenda.
- Índice `(tenant_id, status, start_at)` para filtros de agenda.
- Índices `(tenant_id, pet_id)` e `(tenant_id, tutor_id)` para histórico.
- Sem coluna de preço (preço resolvido no catálogo ao finalizar a venda).

Transições de estado (validadas no service):

```text
agendado ──> em_atendimento ──> concluido   (terminal)
    │               │
    └───────────────┴─────────> cancelado   (terminal)
```

- Intervalo de conflito: `[start_at, start_at + duration_minutes)`.
- Consulta de sobreposição exclui `cancelado`; extremos que se tocam não conflitam.
- Criação bloqueia a linha do usuário profissional na transação antes de verificar/inserir.

### Produto (Product)

Tabela: `products`

| Coluna | Tipo | Restrições / observações |
|--------|------|---------------------------|
| `id` | `UUID` | PK |
| `tenant_id` | `UUID` | NOT NULL, FK -> `tenants.id` |
| `name` | `VARCHAR(150)` | NOT NULL, não vazio |
| `sku` | `VARCHAR(64)` | NULL; único por tenant quando informado |
| `category` | `VARCHAR(80)` | NOT NULL |
| `price` | `NUMERIC(12,2)` | NOT NULL, CHECK >= 0 |
| `stock_quantity` | `INTEGER` | NOT NULL, padrão 0, CHECK >= 0 |
| `minimum_stock` | `INTEGER` | NOT NULL, padrão 0, CHECK >= 0 |
| `is_active` | `BOOLEAN` | NOT NULL, padrão TRUE |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, UTC |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL, UTC |

Constraints / índices:
- `UNIQUE (tenant_id, id)`.
- `UNIQUE (tenant_id, sku)` (SKU anulável; PostgreSQL considera NULLs distintos).
- Índice `(tenant_id, is_active)`.
- Indicação de estoque baixo: `stock_quantity <= minimum_stock`.
- Estoque nunca negativo; toda alteração passa pelo service de estoque com a linha do produto
  bloqueada na transação.

### Movimentação de Estoque (Stock Movement)

Tabela: `stock_movements`

| Coluna | Tipo | Restrições / observações |
|--------|------|---------------------------|
| `id` | `UUID` | PK |
| `tenant_id` | `UUID` | NOT NULL, FK -> `tenants.id` |
| `product_id` | `UUID` | NOT NULL, FK composta `(tenant_id, product_id)` -> `products(tenant_id, id)` |
| `movement_type` | `VARCHAR(20)` | NOT NULL, CHECK em (`entry`, `adjustment`, `sale_out`, `sale_return`) |
| `quantity_delta` | `INTEGER` | NOT NULL, CHECK <> 0 (positivo aumenta, negativo diminui) |
| `balance_after` | `INTEGER` | NOT NULL, CHECK >= 0 |
| `reason` | `VARCHAR(255)` | NULL; obrigatório no service para `entry`/`adjustment` manuais |
| `sale_id` | `UUID` | NULL no banco, FK composta `(tenant_id, sale_id)` -> `sales(tenant_id, id)`; o service preenche em `sale_out`/`sale_return` |
| `created_by_user_id` | `UUID` | NOT NULL, FK composta `(tenant_id, created_by_user_id)` -> `users(tenant_id, id)` |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, UTC |

Constraints / índices:
- `UNIQUE (tenant_id, id)`.
- Índice `(tenant_id, product_id, created_at)` para histórico de estoque.
- Índice `(tenant_id, sale_id)` para conciliação de venda/cancelamento.
- Invariante: `balance_after` = saldo anterior + `quantity_delta`, validado no service sob
  `SELECT ... FOR UPDATE` no produto.
- Regras manuais: `entry` exige `quantity_delta > 0`; `adjustment` exige `quantity_delta <> 0` e
  não pode deixar saldo negativo; ambos exigem `reason`.
- Movimentações de venda: `sale_out` tem delta negativo e `sale_return` delta positivo, ambos
  vinculados à venda.

### Venda (Sale)

Tabela: `sales`

| Coluna | Tipo | Restrições / observações |
|--------|------|---------------------------|
| `id` | `UUID` | PK |
| `tenant_id` | `UUID` | NOT NULL, FK -> `tenants.id` |
| `tutor_id` | `UUID` | NULL, FK composta `(tenant_id, tutor_id)` -> `tutors(tenant_id, id)` |
| `pet_id` | `UUID` | NULL, FK composta `(tenant_id, pet_id)` -> `pets(tenant_id, id)` |
| `payment_method` | `VARCHAR(20)` | NOT NULL, CHECK em (`cash`, `pix`, `debit_card`, `credit_card`) |
| `total_amount` | `NUMERIC(12,2)` | NOT NULL, CHECK >= 0 |
| `status` | `VARCHAR(20)` | NOT NULL, padrão `finalizada`; CHECK em (`finalizada`, `cancelada`) |
| `created_by_user_id` | `UUID` | NOT NULL, FK composta `(tenant_id, created_by_user_id)` -> `users(tenant_id, id)` |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, UTC (horário de finalização) |
| `cancelled_at` | `TIMESTAMPTZ` | NULL, UTC |
| `cancelled_by_user_id` | `UUID` | NULL, FK composta `(tenant_id, cancelled_by_user_id)` -> `users(tenant_id, id)` |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL, UTC |

Constraints / índices:
- `UNIQUE (tenant_id, id)`.
- Índices `(tenant_id, status, created_at)`, `(tenant_id, tutor_id)`, `(tenant_id, pet_id)`.
- CHECK de consistência do cancelamento:
  - `status = 'cancelada'` implica `cancelled_at IS NOT NULL` e
    `cancelled_by_user_id IS NOT NULL`.
  - `status = 'finalizada'` implica ambos os campos de cancelamento NULL.
- `pet_id` exige `tutor_id`, e o pet deve pertencer a esse tutor (validação no service). Itens de
  serviço herdam tutor/pet do próprio agendamento para fins de histórico; se a venda informar
  `tutor_id`/`pet_id` e contiver itens de serviço, todos os agendamentos devem pertencer a esse
  par. Se o cabeçalho não for informado, o service herda o tutor e o pet comuns quando todos os
  agendamentos de serviço compartilham o mesmo tutor/pet; havendo tutores diferentes, o cabeçalho
  fica nulo e cada item é resolvido pelo seu `appointment_id`.

Transições de estado:

```text
finalizada ──> cancelada   (somente Admin, integral, terminal)
```

- A venda nasce `finalizada` ao final da transação do PDV; rascunhos não são persistidos.
- Segundo cancelamento retorna 409 e não altera estoque nem lançamentos novamente.

### Item de Venda (Sale Item)

Tabela: `sale_items`

| Coluna | Tipo | Restrições / observações |
|--------|------|---------------------------|
| `id` | `UUID` | PK |
| `tenant_id` | `UUID` | NOT NULL, FK -> `tenants.id` |
| `sale_id` | `UUID` | NOT NULL, FK composta `(tenant_id, sale_id)` -> `sales(tenant_id, id)` |
| `item_type` | `VARCHAR(10)` | NOT NULL, CHECK em (`product`, `service`) |
| `product_id` | `UUID` | NULL, FK composta `(tenant_id, product_id)` -> `products(tenant_id, id)` |
| `appointment_id` | `UUID` | NULL, FK composta `(tenant_id, appointment_id)` -> `appointments(tenant_id, id)` |
| `description` | `VARCHAR(200)` | NOT NULL (snapshot do nome do produto/serviço) |
| `quantity` | `INTEGER` | NOT NULL, CHECK > 0; deve ser 1 em itens `service` |
| `unit_price` | `NUMERIC(12,2)` | NOT NULL, CHECK >= 0 (snapshot do preço na venda) |
| `subtotal` | `NUMERIC(12,2)` | NOT NULL, CHECK >= 0, CHECK (`subtotal = quantity * unit_price`) |

Constraints / índices:
- `UNIQUE (tenant_id, id)`.
- Índices `(tenant_id, sale_id)`, `(tenant_id, appointment_id)`, `(tenant_id, product_id)`.
- CHECK de consistência do item:
  - `item_type = 'product'` implica `product_id IS NOT NULL`, `appointment_id IS NULL`.
  - `item_type = 'service'` implica `appointment_id IS NOT NULL`, `product_id IS NULL`,
    `quantity = 1`.
- Cada agendamento pode estar em no máximo um item de serviço de venda com status `finalizada`
  (invariante de service sob lock do agendamento). Uma venda cancelada deixa de ter status
  `finalizada` e, portanto, não bloqueia uma nova venda para o mesmo agendamento.
- Preços dos itens são snapshots imutáveis no momento da venda.

### Lançamento Financeiro (Financial Entry)

Tabela: `financial_entries`

| Coluna | Tipo | Restrições / observações |
|--------|------|---------------------------|
| `id` | `UUID` | PK |
| `tenant_id` | `UUID` | NOT NULL, FK -> `tenants.id` |
| `entry_type` | `VARCHAR(20)` | NOT NULL, CHECK em (`revenue`, `reversal`, `expense`) |
| `description` | `VARCHAR(255)` | NOT NULL, não vazio |
| `category` | `VARCHAR(80)` | NULL; obrigatório quando `entry_type = 'expense'` |
| `amount` | `NUMERIC(12,2)` | NOT NULL, CHECK >= 0; `expense` exige > 0 via CHECK condicional |
| `occurred_at` | `TIMESTAMPTZ` | NOT NULL, UTC |
| `source_sale_id` | `UUID` | NULL, FK composta `(tenant_id, source_sale_id)` -> `sales(tenant_id, id)` |
| `created_by_user_id` | `UUID` | NOT NULL, FK composta `(tenant_id, created_by_user_id)` -> `users(tenant_id, id)` |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, UTC |

Constraints / índices:
- `UNIQUE (tenant_id, id)`.
- Índice único parcial `UNIQUE (tenant_id, source_sale_id, entry_type) WHERE source_sale_id IS NOT NULL`
  (uma receita e um estorno por venda).
- Índices `(tenant_id, occurred_at)` e `(tenant_id, entry_type, occurred_at)` para resumos.
- CHECK:
  - `entry_type = 'expense'` implica `category IS NOT NULL`, `source_sale_id IS NULL` e `amount > 0`.
  - `entry_type IN ('revenue', 'reversal')` implica `source_sale_id IS NOT NULL`; `amount >= 0`
    (pode ser `0.00` se o total da venda for zero).
- Receita: criada automaticamente na finalização da venda; `amount = sales.total_amount`,
  `description` referencia a venda, `occurred_at = sales.created_at`,
  `created_by_user_id = sales.created_by_user_id`.
- Estorno: criado automaticamente no cancelamento; `amount = sales.total_amount`, vinculado à
  mesma venda, `occurred_at = sales.cancelled_at`,
  `created_by_user_id = sales.cancelled_by_user_id`.
- Despesa: criada manualmente pelo Admin com descrição, categoria, valor e data local convertida
  para `occurred_at` à meia-noite local do fuso do tenant (armazenado UTC).
- Lançamentos são imutáveis no MVP: sem API de edição/exclusão; somente criação de despesa e
  consulta paginada por período/tipo.

## Resumo de relacionamentos

```text
Tenant 1 ── * User
Tenant 1 ── * Tutor 1 ── * Pet
Tenant 1 ── * Service
Tenant 1 ── * Product 1 ── * StockMovement
Tenant 1 ── * Appointment (* Tutor, * Pet, * Service, * Professional(User))
Tenant 1 ── * Sale (* Tutor/Pet opcionais, created_by User)
Sale 1 ── * SaleItem (* Product opcional, * Appointment opcional)
Sale 1 ── 0..1 FinancialEntry (revenue)
Sale 1 ── 0..1 FinancialEntry (reversal)
Tenant 1 ── * FinancialEntry (expense)
```

Todos os relacionamentos são escopados por `tenant_id`; FKs compostas e validações de service
impedem vínculos entre tenants.

## Consultas derivadas e regras de validação

- **Busca de tutores**: escopada por tenant, ativos por padrão, correspondência parcial
  case-insensitive em nome, telefone e e-mail; paginação limit/offset.
- **Histórico de tutor/pet**: união de agendamentos e vendas ligados diretamente pelo cabeçalho
  ou, para itens de serviço, pelo agendamento de cada item, timestamps convertidos para o fuso do
  tenant na exibição, ordenados cronologicamente; inclui referências inativas.
- **Listagem de agenda**: filtro por dia local convertido para intervalo UTC semiaberto,
  profissional opcional, status opcional; ordenação por `start_at`; perfil Profissional forçado
  para si mesmo + dia local atual.
- **Consulta de sobreposição**: para candidato `[inicio, fim)` e profissional, buscar
  agendamentos com `tenant_id = :tenant_id AND professional_id = :id AND status <> 'cancelado'
  AND start_at < :fim AND (start_at + duration_minutes * interval '1 minute') > :inicio`.
- **Transação de finalização do PDV**: selecionar produtos/agendamentos referenciados para
  update em ordem determinística de id; validar tudo; resolver preços atuais; confirmar estoque;
  inserir venda/itens; atualizar estoque; inserir movimentações `sale_out`; inserir receita;
  commit uma vez.
- **Transação de cancelamento**: bloquear venda; exigir `status = 'finalizada'`; atualizar para
  `cancelada` com data/usuário; para cada item de produto criar movimentação `sale_return` e
  aumentar estoque; inserir estorno financeiro; commit uma vez; segunda tentativa falha.
- **Resumo financeiro**: período `[inicio 00:00 fuso tenant, (fim + 1 dia) 00:00 fuso tenant)`
  convertido para UTC; `total_revenue = SUM(revenue) - SUM(reversal)`,
  `total_expense = SUM(expense)`, `balance = total_revenue - total_expense`, strings decimais
  exatas com duas casas.
- **Consulta financeira**: listagem paginada de lançamentos do tenant no mesmo período local,
  com filtro opcional por `entry_type`, ordenada por `occurred_at`/`created_at` decrescentes.
- **Regra do último Admin ativo**: antes de desativar/atualizar/remover perfil de usuário
  `admin`, bloquear a linha do tenant na transação e contar outros Admins ativos no mesmo tenant;
  rejeitar se nenhum restar. Reset de senha pelo Admin marca `must_change_password = TRUE`;
  usuário troca senha verificando senha atual; novo hash Argon2id.

## Plano de migrations (Alembic)

A migration inicial cria, em ordem de dependência: `tenants`, `users`, `tutors`, `pets`,
`services`, `products`, `appointments`, `sales`, `sale_items`, `stock_movements` e
`financial_entries`, incluindo todos os CHECKs, FKs compostas, índice único parcial e índices
listados. Migrations seguintes devem ser aditivas/consistentes com PostgreSQL 15+ em produção; sem
migration destrutiva sem backup/plano de rollback. Testes executam migrations contra banco de
teste PostgreSQL limpo para validar criação e constraints.
