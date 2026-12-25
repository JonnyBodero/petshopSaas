# Guia de Validação Rápida: petshopSaas MVP

**Feature**: `001-petshop-saas-mvp`
**Data**: 2026-12-25
**Objetivo**: executar o MVP localmente e validar os cenários ponta a ponta que comprovam o
funcionamento da feature. Este guia contém comandos e resultados esperados; a implementação
pertence a `tasks.md` e ao código-fonte.

## Pré-requisitos

- Docker Engine 24+ e Docker Compose v2 (`docker compose version`).
- `uv` 0.4+ (necessário para comandos locais de desenvolvimento/teste; opcional se tudo rodar
  dentro do contêiner da API).
- `curl` e, opcionalmente, `jq`.
- Portas locais livres `8000` (API) e `5432` (PostgreSQL), ou outra porta definida em
  `POSTGRES_PORT` no `.env` caso `5432` já esteja em uso.

## Configuração do Ambiente

Na raiz do repositório:

```bash
cp .env.example .env
# Edite .env e defina um JWT_SECRET forte (>= 32 bytes); nunca versione .env
```

Chaves obrigatórias em `.env.example` (os nomes finais podem ser ampliados na implementação, mas
estas são o contrato mínimo):

- `DATABASE_URL=postgresql+psycopg://petshop:petshop@db:5432/petshop`
- `JWT_SECRET=defina-um-segredo-aleatorio-com-32-bytes-ou-mais`
- `JWT_TTL_MINUTES=60`
- `TZ=UTC`
- `TEST_DATABASE_URL=postgresql+psycopg://petshop:petshop@db:5432/petshop_test`

O `.env` é ignorado pelo versionamento; `.env.example` contém apenas placeholders sem segredos
reais. Configurações são carregadas por `pydantic-settings`; a aplicação valida o tamanho mínimo
do segredo JWT e falha na inicialização se ele estiver inválido. Se a porta local `5432` estiver
ocupada, adicione `POSTGRES_PORT=5433` ao `.env`; dentro da rede do Compose o banco continua em
`db:5432`.

## Executar a Aplicação

```bash
docker compose up --build -d
docker compose ps                 # api e db devem estar em execução/saudáveis
curl -fsS http://localhost:8000/health
# Esperado: {"status":"ok"}
```

O comando de inicialização do contêiner da API aplica as migrations Alembic com
`uv run alembic upgrade head` antes de iniciar o Uvicorn. Para aplicar migrations manualmente:

```bash
docker compose exec api uv run alembic upgrade head
```

Não há seed obrigatório para uso local: o primeiro tenant e o primeiro Admin são criados pelo
endpoint público `POST /api/v1/tenants/register`. As fixtures de teste criam dois tenants com
usuários de todos os perfis para a suíte automatizada.

A documentação interativa da API fica em `http://localhost:8000/docs`. Para parar:

```bash
docker compose down
```

Use `docker compose down -v` somente se quiser apagar os dados locais do banco.

## Executar os Testes

```bash
docker compose up -d db
# Crie o banco de testes uma única vez, se ainda não existir:
docker compose exec db createdb -U petshop petshop_test
docker compose run --rm api uv run pytest
```

Resultado esperado: todas as suítes `tests/unit`, `tests/integration` e `tests/security` passam
contra PostgreSQL real. A fixture de sessão executa as migrations Alembic em
`TEST_DATABASE_URL`, limpa os dados entre os testes e cria pelo menos dois tenants com usuários de
todos os perfis. Os testes não usam SQLite nem exigem acesso à internet.

## Cenários de Validação Ponta a Ponta

Use dois petshops e os respectivos tokens para comprovar todos os critérios de sucesso. Os
horários e datas abaixo são exemplos; substitua por datas atuais/futuras no fuso do tenant.
Defina `BASE=http://localhost:8000` e, se tiver `jq`, capture o token com
`TOKEN=$(... | jq -r .access_token)`.

### 1. Onboarding, Login e Perfil do Tenant (SC-001, FR-001–FR-009)

1. `POST /api/v1/tenants/register` com nome do tenant, timezone e dados válidos do Admin ->
   `201` com tenant + Admin; nenhum hash de senha é retornado.
2. Repita com o mesmo e-mail de Admin -> `409 EMAIL_ALREADY_REGISTERED` e nenhum tenant parcial é
   criado.
3. `POST /api/v1/auth/login` com credenciais válidas -> `200` com JWT, `must_change_password:
   false`, perfil `admin`. Senha incorreta, e-mail inexistente ou usuário inativo -> `401
   INVALID_CREDENTIALS` com mensagem genérica pt-BR.
4. Admin cria um Atendente e um Profissional via `POST /api/v1/users` e lista com
   `GET /api/v1/users`.
5. Admin redefine a senha de um usuário via `POST /api/v1/users/{id}/reset-password` -> `200`
   com senha temporária devolvida uma única vez. O usuário faz login e recebe
   `must_change_password: true`; `GET /api/v1/tutors` retorna `403 PASSWORD_CHANGE_REQUIRED`;
   `POST /api/v1/auth/change-password` retorna `204`; depois disso as rotas de negócio passam a
   funcionar.
6. Tentar desativar ou rebaixar o único Admin ativo -> `409 LAST_ADMIN_REQUIRED`.

Exemplo mínimo de onboarding e login:

```bash
curl -sS -X POST "$BASE/api/v1/tenants/register" \
  -H 'Content-Type: application/json' \
  -d '{"tenant_name":"Petshop A","timezone":"America/Sao_Paulo",
       "admin_name":"Maria Admin","admin_email":"maria.a@example.com",
       "admin_password":"SenhaForte123!"}'

TOKEN_A=$(curl -sS -X POST "$BASE/api/v1/auth/login" \
  -H 'Content-Type: application/json' \
  -d '{"email":"maria.a@example.com","password":"SenhaForte123!"}' | jq -r .access_token)
```

### 2. Isolamento entre Tenants (SC-005, FR-009/FR-034/FR-035)

1. Cadastre Tenant A e Tenant B; crie tutores, pets, serviços, produtos, agendamentos e vendas
   nos dois.
2. Com o JWT do Admin do Tenant A, chame GET/PATCH/desativar/histórico usando IDs do Tenant B em
   todos os tipos de recurso -> cada chamada retorna `404 NOT_FOUND` sem dados do Tenant B no
   corpo (inclusive referências do Tenant B enviadas no corpo de agendamentos, vendas e
   movimentações).
3. Crie listagens, buscas e filtros no Tenant A -> os resultados contêm apenas registros do
   Tenant A.
4. JWT adulterado ou expirado -> `401`; token de usuário desativado -> `401`; Atendente em rotas
   de usuários/financeiro e Profissional em rotas administrativas ou PDV -> `403`.
5. Inative um tutor, pet, serviço e produto; verifique que eles desaparecem das listagens padrão e
   são rejeitados em novos agendamentos/vendas (`422 INACTIVE_REFERENCE`), mas continuam
   resolvíveis em históricos e detalhes de vendas antigas. Reative-os e confirme o retorno às
   listagens ativas.
6. Tente exclusão física (`DELETE`) nos endpoints de recurso existentes (ex.: usuários, tutores,
   pets, serviços e produtos) -> não suportado (`405`); os registros permanecem.

### 3. Tutores, Pets, Busca e Histórico (SC-002, FR-010–FR-013)

1. Como Admin ou Atendente, `POST /api/v1/tutors` com nome e contato -> `201`; crie um ou mais
   pets via `POST /api/v1/tutors/{tutor_id}/pets` com porte, espécie, raça, data aproximada de
   nascimento, peso e observações de saúde/alergias/comportamento -> `201`.
2. Busque `GET /api/v1/tutors?q=...` por trecho de nome, telefone e e-mail, variando
   maiúsculas/minúsculas -> correspondências parciais apenas do tenant.
3. Tutores/pets inativos ficam fora por padrão; `include_inactive=true` os retorna para gestão.
4. Depois dos cenários de agenda e vendas, `GET /api/v1/tutors/{id}/history` e
   `GET /api/v1/pets/{id}/history` retornam itens cronológicos (mais recentes primeiro) com
   referências inativas resolvidas.

### 4. Serviços, Agenda, Conflitos e Status (SC-003, SC-008, FR-014–FR-020)

1. Admin cria serviço com duração de 60 minutos e preços por porte `small`/`medium`/`large` ->
   `201`; Atendente pode ler serviços, mas não criar/editar.
2. Atendente agenda o profissional P para o pet de porte `medium` às 10:00 com esse serviço ->
   `201` com `status: "agendado"` e `duration_minutes: 60`.
3. Tentar agendar P às 10:30 ou 10:59 -> `409 APPOINTMENT_CONFLICT` com mensagem pt-BR. Agendar
   às 11:00 (limite que apenas toca) -> `201`.
4. Envie duas requisições simultâneas para o mesmo profissional no mesmo intervalo livre ->
   exatamente uma recebe `201` e a outra `409 APPOINTMENT_CONFLICT`; o banco contém apenas um
   agendamento ativo para o intervalo.
5. Transicione o agendamento das 10:00 por `agendado -> em_atendimento -> concluido` -> `200`;
   transições inválidas (ex.: `concluido -> cancelado`, `agendado -> concluido`) -> `422
   INVALID_STATUS_TRANSITION`.
6. Cancele um agendamento ativo (`agendado` ou `em_atendimento`) -> `status: "cancelado"`; agendar
   o mesmo profissional/horário agora retorna `201`.
7. Filtre `GET /api/v1/appointments?date=YYYY-MM-DD&professional_id=...&status=...` -> resultados
   ordenados por horário de início crescente, respeitando o fuso do tenant em torno da meia-noite
   local.
8. Para o JWT do Profissional: `GET /api/v1/appointments` retorna apenas os próprios atendimentos
   do dia atual no fuso do tenant (com resumo de pet, tutor e serviço); pedir outro profissional
   ou outra data -> `403`; atualizar status de atendimento próprio funciona; tentar atualizar
   atendimento de outro profissional do mesmo tenant -> `403`; recurso de outro tenant -> `404`.
   Use um agendamento no dia atual do fuso do tenant para essa verificação, pois datas futuras não
   aparecem para o Profissional.

### 5. Produtos, Estoque, PDV e Regra de Preço (SC-004, SC-010, FR-021–FR-028)

1. Admin cria produto com preço, estoque atual e estoque mínimo -> `201`; `low_stock` reflete
   `stock_quantity <= minimum_stock`. SKU repetido no mesmo tenant -> `409 SKU_ALREADY_EXISTS`.
2. Admin registra `entry` `+10` com motivo -> `201`, o estoque aumenta e a movimentação contém
   `balance_after`. Ajuste manual que deixaria o estoque negativo -> `422 INSUFFICIENT_STOCK` sem
   alteração; motivo ausente -> `422`.
3. Conclua um agendamento de um pet `medium`. Altere `price_medium` do serviço no catálogo. Crie
   uma venda (`POST /api/v1/sales`) com esse agendamento e um produto, pagamento `pix`: os itens
   usam o **novo preço vigente** de `price_medium` e o preço atual do produto; o total é a soma
   exata; o estoque do produto diminui pela quantidade vendida; existe movimentação `sale_out`;
   existe lançamento `revenue` igual ao total; a venda nasce `finalizada`.
4. Verifique que agendamentos `agendado`, `em_atendimento` ou `cancelado` são rejeitados, que um
   agendamento já incluído em venda `finalizada` retorna `422 SERVICE_ALREADY_SOLD`, e que
   estoque insuficiente rejeita toda a venda sem alterar estoque, movimentações, venda ou
   receita.
5. Confirme que uma falha em qualquer etapa não deixa registros parciais (transação atômica).
6. Inative produto/serviço/tutor/pet e tente usá-los em nova venda -> `422 INACTIVE_REFERENCE`;
   referências de outro tenant -> `404`.

### 6. Cancelamento de Venda e Estorno (SC-009, FR-036)

1. Como Admin, `POST /api/v1/sales/{sale_id}/cancel` sem corpo -> `200`, `status: "cancelada"`,
   `cancelled_at` e `cancelled_by_user_id` preenchidos; os itens originais permanecem. Corpo JSON
   malformado retorna `400 BAD_REQUEST`; corpo JSON (inclusive `{}`) ou query adicional retorna
   `422 VALIDATION_ERROR`, sem alterar a venda.
2. O estoque dos produtos volta à quantidade anterior à venda; uma movimentação `sale_return`
   registra o delta positivo; um lançamento `reversal` igual ao total da venda é vinculado à venda
   original.
3. Repetir o cancelamento -> `409 SALE_ALREADY_CANCELLED`; estoque e lançamentos financeiros não
   mudam. Em duas tentativas simultâneas, apenas uma retorna `200` e a outra `409`, sem duplicar
   estoque/estorno.
4. Como Atendente ou Profissional, cancelar -> `403`.
5. O resumo financeiro do período mostra a venda cancelada contribuindo com zero no total líquido
   de receitas (receita original e estorno se anulam).

### 7. Resumo Financeiro e Despesas (SC-006, FR-028–FR-030)

1. Admin cadastra despesa com descrição, categoria, valor decimal positivo e data local -> `201`;
   o resumo inclui o valor em `total_expense`.
2. `GET /api/v1/financial/summary?start_date=...&end_date=...` retorna strings decimais para
   `total_revenue` (líquido de estornos), `total_expense` e `balance = total_revenue -
   total_expense`; período vazio retorna `"0.00"` em todos os totais.
3. `GET /api/v1/financial/entries?start_date=...&end_date=...&entry_type=revenue` lista a receita
   gerada pela venda com valor igual ao total; com `entry_type=reversal`, lista o estorno da venda
   cancelada vinculado à venda original; com `entry_type=expense`, lista as despesas manuais.
4. Os limites do período respeitam o fuso do tenant: uma venda/despesa próxima à meia-noite local
   entra no dia local correto, inclusive quando o intervalo UTC cruza a meia-noite. `start_date >
   end_date` -> `422 INVALID_PERIOD`.
5. Atendente/Profissional acessando qualquer endpoint financeiro -> `403`.

### 8. Validação, Mensagens de Erro e Localização (SC-007, FR-031–FR-033)

1. Campo obrigatório ausente, decimal/quantidade inválida, `start_at` sem timezone, timezone
   inválido, valor de enum desconhecido e campo desconhecido -> `422 VALIDATION_ERROR` com
   mensagens pt-BR identificando o campo ou a regra; nenhum corpo de erro contém stack trace ou
   detalhes internos.
2. Cálculos monetários nunca usam ponto flutuante; verifique respostas com strings exatas de duas
   casas decimais, inclusive `"0.00"` quando aplicável.
3. Respostas da API exibem timestamps no offset do fuso do tenant; os valores persistidos no
   banco estão em UTC.

## Estado Final Esperado

Depois de todos os cenários:

- As cinco histórias de usuário são demonstráveis pela API.
- O acesso cruzado entre tenants é bloqueado em todos os recursos e papéis.
- Agendamentos concorrentes não conseguem reservar duas vezes o mesmo profissional.
- Finalização e cancelamento de vendas mantêm itens, movimentações de estoque e lançamentos
  financeiros consistentes tanto no sucesso quanto no rollback.
- O resumo financeiro confere com receitas finalizadas menos estornos menos despesas no período
  local.
- Os erros exibem mensagens compreensíveis em pt-BR e a suíte `pytest` está verde.
