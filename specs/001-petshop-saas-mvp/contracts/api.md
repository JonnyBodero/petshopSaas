# Contrato da API: petshopSaas MVP

**Feature**: `001-petshop-saas-mvp`
**Base URL**: `/api/v1` (o endpoint de saúde é `/health`)
**Content-Type**: `application/json`, salvo indicação contrária
**Fonte**: `specs/001-petshop-saas-mvp/spec.md` e `data-model.md`

## Regras Transversais

- **Autenticação**: endpoints protegidos exigem `Authorization: Bearer <JWT>`. O JWT é emitido
  pelo login e contém `sub`, `tenant_id`, `role`, `iat`, `exp` e `jti`. O servidor deriva o tenant
  ativo do usuário/token autenticado; requisições NÃO DEVEM informar `tenant_id` em path, query,
  header ou corpo em operações de domínio. Campos `tenant_id` enviados pelo cliente são rejeitados
  na validação.
- **Papéis**: `admin` (Admin), `attendant` (Atendente), `professional` (Profissional). As
  verificações de papel ocorrem nas dependências de rota e nas regras de negócio que dependem do
  papel (por exemplo, `include_inactive`, cancelamento de venda e endpoints financeiros).
  Identificadores de recursos de outro tenant retornam **404** para não revelar existência;
  usuário autenticado sem permissão para a operação retorna **403**.
- **Troca obrigatória de senha**: quando `must_change_password = true`, somente
  `POST /api/v1/auth/change-password` e `GET /api/v1/auth/me` são permitidos; os demais endpoints
  autenticados retornam **403** com código `PASSWORD_CHANGE_REQUIRED`.
- **Senhas**: política de 8 a 128 caracteres. Senhas são armazenadas apenas como hash Argon2id e
  nunca aparecem em respostas, logs ou mensagens de erro, exceto a senha temporária devolvida uma
  única vez pelo reset do Admin (alta entropia, mínimo de 16 caracteres).
- **Dinheiro**: valores monetários são strings JSON com duas casas decimais (ex.: `"129.90"`).
  Não são aceitos nem retornados números de ponto flutuante para dinheiro.
- **Timestamps**: respostas usam ISO 8601 com o offset UTC do fuso do tenant (ex.:
  `2026-12-25T10:00:00-03:00`). Timestamps de entrada DEVEM conter offset ou `Z` (`start_at`);
  datetimes sem timezone são rejeitados. O armazenamento é sempre em UTC.
- **Datas**: datas `YYYY-MM-DD` em requisições são interpretadas no fuso configurado do tenant.
  Respostas somente-data preservam a data local do negócio.
- **Identificadores**: strings UUID.
- **Paginação**: endpoints de listagem aceitam `limit` (padrão 50, máximo 100) e `offset` (padrão
  0) e retornam:
  ```json
  { "items": [], "total": 0, "limit": 50, "offset": 0 }
  ```
- **Envelope de erro**:
  ```json
  {
    "code": "VALIDATION_ERROR",
    "message": "Dados inválidos.",
    "errors": [
      { "field": "name", "message": "Campo obrigatório." }
    ]
  }
  ```
  `errors` é opcional/vazio em erros de negócio sem campo associado. As mensagens são sempre
  legíveis em pt-BR; detalhes internos e stack traces nunca são retornados.

### Códigos de Erro e Status HTTP

| HTTP | Código | Quando ocorre |
|------|--------|---------------|
| 400 | `BAD_REQUEST` | Requisição malformada que não pode ser interpretada |
| 401 | `AUTHENTICATION_REQUIRED` | Header `Authorization` ausente ou malformado |
| 401 | `INVALID_CREDENTIALS` | Falha de login (mesma mensagem para e-mail inexistente, senha incorreta e usuário inativo) |
| 401 | `INVALID_TOKEN` | JWT expirado, adulterado ou inválido |
| 403 | `FORBIDDEN` | Papel autenticado sem permissão para a operação |
| 403 | `PASSWORD_CHANGE_REQUIRED` | Senha temporária precisa ser trocada antes de acessar o recurso |
| 404 | `NOT_FOUND` | Recurso não existe no tenant do chamador (inclui IDs de outro tenant, em path ou corpo) |
| 409 | `APPOINTMENT_CONFLICT` | Sobreposição de agendamento para o mesmo profissional |
| 409 | `EMAIL_ALREADY_REGISTERED` | E-mail de login já cadastrado globalmente |
| 409 | `SKU_ALREADY_EXISTS` | SKU já usado por outro produto do mesmo tenant |
| 409 | `LAST_ADMIN_REQUIRED` | Operação deixaria o tenant sem nenhum Admin ativo |
| 409 | `SALE_ALREADY_CANCELLED` | Tentativa de cancelar venda já cancelada |
| 422 | `VALIDATION_ERROR` | Campo obrigatório ausente, tipo/formato inválido, valor fora da faixa, referência incompatível, transição inválida ou parâmetro/corpo não aceito |
| 422 | `INSUFFICIENT_STOCK` | Venda ou ajuste de estoque deixaria o saldo negativo |
| 422 | `INVALID_STATUS_TRANSITION` | Transição de status de agendamento não permitida |
| 422 | `INACTIVE_REFERENCE` | Tutor, pet, serviço, produto ou profissional inativo usado em nova operação |
| 422 | `SERVICE_ALREADY_SOLD` | Agendamento concluído já incluído em outra venda com status `finalizada` |
| 422 | `INVALID_PERIOD` | `start_date` posterior a `end_date` na listagem ou no resumo financeiro |

Referências para registros inexistentes ou de outro tenant, em path ou no corpo, retornam
`404 NOT_FOUND` com mensagem genérica em pt-BR. Registros existentes no tenant, porém inativos
quando a operação exige atividade, retornam `422 INACTIVE_REFERENCE`.

## Schemas de Recursos

### Tenant
```json
{
  "id": "uuid",
  "name": "Petshop Exemplo",
  "timezone": "America/Sao_Paulo"
}
```

### Usuário (User)
```json
{
  "id": "uuid",
  "name": "Maria Admin",
  "email": "maria@example.com",
  "role": "admin",
  "is_active": true,
  "must_change_password": false
}
```
Valores de `role` (rótulos em pt-BR): `admin` (Admin), `attendant` (Atendente), `professional`
(Profissional).

### Tutor
```json
{
  "id": "uuid",
  "name": "João Tutor",
  "phone": "+5511999999999",
  "email": "joao@example.com",
  "notes": "Prefere contato por WhatsApp",
  "is_active": true
}
```

### Pet
```json
{
  "id": "uuid",
  "tutor_id": "uuid",
  "name": "Rex",
  "species": "cachorro",
  "breed": "SRD",
  "size": "medium",
  "birth_date": "2022-05-10",
  "weight_kg": "12.50",
  "health_notes": "Alergia a shampoo com perfume",
  "is_active": true
}
```
`size`: `small`, `medium`, `large` (portes pequeno, médio e grande).

### Serviço (Service)
```json
{
  "id": "uuid",
  "name": "Banho",
  "estimated_duration_minutes": 60,
  "price_small": "45.00",
  "price_medium": "60.00",
  "price_large": "80.00",
  "is_active": true
}
```

### Agendamento (Appointment)
```json
{
  "id": "uuid",
  "tutor_id": "uuid",
  "pet_id": "uuid",
  "service_id": "uuid",
  "professional_id": "uuid",
  "start_at": "2026-12-25T10:00:00-03:00",
  "duration_minutes": 60,
  "status": "agendado",
  "notes": "Pet ansioso",
  "pet": {
    "id": "uuid",
    "name": "Rex",
    "species": "cachorro",
    "breed": "SRD",
    "size": "medium"
  },
  "tutor": {
    "id": "uuid",
    "name": "João Tutor",
    "phone": "+5511999999999"
  },
  "service": {
    "id": "uuid",
    "name": "Banho"
  },
  "created_at": "2026-12-20T14:00:00-03:00",
  "updated_at": "2026-12-20T14:00:00-03:00"
}
```
`status` usa os tokens exatos da especificação: `agendado`, `em_atendimento`, `concluido`,
`cancelado`. `duration_minutes` é o snapshot da duração do serviço no agendamento; o preço não é
armazenado no agendamento. Os resumos `pet`, `tutor` e `service` acompanham as respostas de
agenda para que o Profissional tenha os dados necessários ao atendimento sem acessar cadastros
administrativos. Registros inativos referenciados continuam resolvíveis nesses resumos.

### Produto (Product)
```json
{
  "id": "uuid",
  "name": "Ração Premium 10kg",
  "sku": "RAC-10",
  "category": "Rações",
  "price": "189.90",
  "stock_quantity": 12,
  "minimum_stock": 3,
  "is_active": true,
  "low_stock": false
}
```
`low_stock` é calculado como `stock_quantity <= minimum_stock`.

### Movimentação de Estoque (StockMovement)
```json
{
  "id": "uuid",
  "product_id": "uuid",
  "movement_type": "entry",
  "quantity_delta": 10,
  "balance_after": 22,
  "reason": "Compra de fornecedor",
  "sale_id": null,
  "created_by_user_id": "uuid",
  "created_at": "2026-12-25T09:00:00-03:00"
}
```
`movement_type`: `entry`, `adjustment`, `sale_out`, `sale_return`.

### Venda (Sale)
```json
{
  "id": "uuid",
  "tutor_id": "uuid",
  "pet_id": "uuid",
  "payment_method": "pix",
  "total_amount": "150.00",
  "status": "finalizada",
  "created_by_user_id": "uuid",
  "created_at": "2026-12-25T11:30:00-03:00",
  "cancelled_at": null,
  "cancelled_by_user_id": null,
  "items": [
    {
      "id": "uuid",
      "item_type": "product",
      "product_id": "uuid",
      "appointment_id": null,
      "description": "Ração Premium 10kg",
      "quantity": 1,
      "unit_price": "189.90",
      "subtotal": "189.90"
    },
    {
      "id": "uuid",
      "item_type": "service",
      "product_id": null,
      "appointment_id": "uuid",
      "description": "Banho",
      "quantity": 1,
      "unit_price": "60.00",
      "subtotal": "60.00"
    }
  ]
}
```
`payment_method`: `cash` (dinheiro), `pix`, `debit_card` (cartão de débito), `credit_card`
(cartão de crédito). `status`: `finalizada` ou `cancelada`. `tutor_id`, `pet_id`,
`cancelled_at` e `cancelled_by_user_id` podem ser `null` quando não aplicáveis.

### Lançamento Financeiro e Resumo Financeiro
```json
{
  "id": "uuid",
  "entry_type": "expense",
  "description": "Energia elétrica",
  "category": "Utilidades",
  "amount": "240.00",
  "occurred_at": "2026-12-25T00:00:00-03:00",
  "source_sale_id": null,
  "created_by_user_id": "uuid",
  "created_at": "2026-12-25T12:00:00-03:00"
}
```
`entry_type`: `revenue`, `reversal`, `expense`.

```json
{
  "start_date": "2026-12-01",
  "end_date": "2026-12-31",
  "total_revenue": "1050.00",
  "total_expense": "240.00",
  "balance": "810.00"
}
```
`total_revenue` é líquido de estornos (`SUM(revenue) - SUM(reversal)`); `total_expense` é a soma
das despesas; `balance = total_revenue - total_expense`.

### Item de Histórico (HistoryItem)
```json
{
  "type": "appointment",
  "id": "uuid",
  "occurred_at": "2026-12-25T10:00:00-03:00",
  "description": "Banho — Rex",
  "status": "concluido",
  "amount": "60.00"
}
```
`type`: `appointment` ou `sale`; `amount` está presente quando aplicável (total da venda ou preço
do serviço quando conhecido/registrado) e é `null` caso contrário. Ordenação padrão: mais recente
primeiro.

## Endpoints Públicos

### `GET /health`
- Autenticação: nenhuma. Retorna `200 {"status": "ok"}` quando a API e uma verificação básica do
  banco funcionam; `503` se o banco estiver indisponível.

### `POST /api/v1/tenants/register`
- Autenticação: nenhuma. Cria tenant e primeiro Admin atomicamente.
- Requisição:
  ```json
  {
    "tenant_name": "Petshop Exemplo",
    "timezone": "America/Sao_Paulo",
    "admin_name": "Maria Admin",
    "admin_email": "maria@example.com",
    "admin_password": "SenhaForte123!"
  }
  ```
  `timezone` é opcional e tem padrão `America/Sao_Paulo`; timezone IANA inválido retorna `422`.
  `admin_password` deve ter de 8 a 128 caracteres.
- Respostas:
  - `201`: `{"tenant": Tenant, "admin": User}` (`admin.role = "admin"`, `is_active = true`,
    `must_change_password = false`).
  - `409 EMAIL_ALREADY_REGISTERED` se o e-mail já existir.
  - `422 VALIDATION_ERROR` para campos inválidos; nenhum tenant ou usuário parcial é criado.

### `POST /api/v1/auth/login`
- Autenticação: nenhuma.
- Requisição: `{"email": "maria@example.com", "password": "..."}`. O e-mail é normalizado para
  minúsculas na busca.
- Resposta `200`:
  ```json
  {
    "access_token": "jwt",
    "token_type": "bearer",
    "expires_in": 3600,
    "must_change_password": false,
    "user": User
  }
  ```
- Falha: `401 INVALID_CREDENTIALS` com a mensagem genérica `"E-mail ou senha inválidos."` (mesma
  para e-mail inexistente, senha incorreta e usuário inativo).

## Endpoints de Identidade Autenticada

### `GET /api/v1/auth/me`
- Autenticação: qualquer usuário ativo autenticado, inclusive com `must_change_password=true`.
- Retorna `200 User` do usuário atual.

### `POST /api/v1/auth/change-password`
- Autenticação: qualquer usuário ativo autenticado, inclusive com `must_change_password=true`.
- Requisição: `{"current_password": "...", "new_password": "..."}`
- Resposta: `204 No Content`; limpa `must_change_password`. A nova senha deve satisfazer a
  política (8 a 128 caracteres) e ser diferente da senha atual.
- Erros: senha atual incorreta, nova senha inválida ou igual à atual retornam `422
  VALIDATION_ERROR`; o token autenticado permanece válido para nova tentativa.

## Endpoints de Configuração do Tenant

### `GET /api/v1/tenant`
- Papéis: Admin. Retorna `200 Tenant`.

### `PATCH /api/v1/tenant`
- Papéis: Admin.
- Requisição: `{"name": "...", "timezone": "IANA/Zone"}` com ambos os campos opcionais; campos
  desconhecidos são rejeitados.
- Resposta: `200 Tenant`. Timezone inválido retorna `422`.

## Endpoints de Gestão de Usuários (somente Admin)

| Método | Caminho | Requisição | Sucesso |
|--------|---------|------------|---------|
| POST | `/api/v1/users` | `{name, email, password, role}` | `201 User` |
| GET | `/api/v1/users` | `include_inactive?` (padrão false), `limit`, `offset` | `200` lista paginada de `User` |
| GET | `/api/v1/users/{user_id}` | — | `200 User` |
| PATCH | `/api/v1/users/{user_id}` | opcional `{name, role}` | `200 User` |
| POST | `/api/v1/users/{user_id}/deactivate` | — | `200 User` |
| POST | `/api/v1/users/{user_id}/reactivate` | — | `200 User` |
| POST | `/api/v1/users/{user_id}/reset-password` | — | `200 {user_id, temporary_password, must_change_password: true}` |

Regras:
- `email` é armazenado em minúsculas e é globalmente único (`409 EMAIL_ALREADY_REGISTERED`); a
  senha é obrigatória na criação (8 a 128 caracteres) e armazenada somente como hash; `role` deve
  ser `admin`, `attendant` ou `professional`.
- Desativar, rebaixar ou alterar o papel do último Admin ativo resulta em `409
  LAST_ADMIN_REQUIRED`. A operação bloqueia a linha do tenant antes de contar Admins ativos.
- `reset-password` devolve a senha temporária apenas uma vez; o usuário deve trocá-la no próximo
  login antes de acessar qualquer outra rota. Não existe autoatendimento por e-mail no MVP.
- Usuários de outro tenant retornam `404`. Depois de desativado, o login e tokens existentes
  passam a ser rejeitados.

## Endpoints de Tutores e Pets (Admin e Atendente)

| Método | Caminho | Requisição | Sucesso |
|--------|---------|------------|---------|
| POST | `/api/v1/tutors` | `{name, phone?, email?, notes?}` | `201 Tutor` |
| GET | `/api/v1/tutors` | `q?`, `include_inactive?`, `limit`, `offset` | `200` lista paginada de `Tutor` |
| GET | `/api/v1/tutors/{tutor_id}` | — | `200 Tutor` |
| PATCH | `/api/v1/tutors/{tutor_id}` | opcional `{name, phone, email, notes}` | `200 Tutor` |
| POST | `/api/v1/tutors/{tutor_id}/deactivate` | — | `200 Tutor` |
| POST | `/api/v1/tutors/{tutor_id}/reactivate` | — | `200 Tutor` |
| GET | `/api/v1/tutors/{tutor_id}/history` | `limit`, `offset` | `200` lista paginada de `HistoryItem` |
| POST | `/api/v1/tutors/{tutor_id}/pets` | `{name, species, breed?, size, birth_date?, weight_kg?, health_notes?}` | `201 Pet` |
| GET | `/api/v1/tutors/{tutor_id}/pets` | `include_inactive?`, `limit`, `offset` | `200` lista paginada de `Pet` |
| GET | `/api/v1/pets/{pet_id}` | — | `200 Pet` |
| PATCH | `/api/v1/pets/{pet_id}` | opcional campos de Pet | `200 Pet` |
| POST | `/api/v1/pets/{pet_id}/deactivate` | — | `200 Pet` |
| POST | `/api/v1/pets/{pet_id}/reactivate` | — | `200 Pet` |
| GET | `/api/v1/pets/{pet_id}/history` | `limit`, `offset` | `200` lista paginada de `HistoryItem` |

Regras:
- A busca `q` de tutores corresponde, sem diferenciar maiúsculas/minúsculas, a `name`, `phone`
  ou `email`; tutores inativos ficam fora por padrão e são incluídos com `include_inactive=true`.
- O pet pertence ao tutor indicado no path e ao mesmo tenant. Pet inexistente ou de outro
  tutor/tenant no caminho aninhado retorna `404`.
- `GET` por ID e históricos resolvem registros inativos referenciados; as listagens padrão
  excluem inativos.
- A remoção é somente lógica; não há endpoints `DELETE` (retornam `405`) e nenhuma exclusão
  física é permitida. Registros inativos não são aceitos em novos agendamentos ou vendas, mas
  permanecem visíveis em históricos e lançamentos já existentes.

## Endpoints do Catálogo de Serviços

| Método | Caminho | Papéis | Requisição | Sucesso |
|--------|---------|--------|------------|---------|
| POST | `/api/v1/services` | Admin | `{name, estimated_duration_minutes, price_small, price_medium, price_large}` | `201 Service` |
| GET | `/api/v1/services` | Admin, Atendente | `include_inactive?`, `limit`, `offset` | `200` lista paginada de `Service` |
| GET | `/api/v1/services/{service_id}` | Admin, Atendente | — | `200 Service` |
| PATCH | `/api/v1/services/{service_id}` | Admin | opcional campos de Service | `200 Service` |
| POST | `/api/v1/services/{service_id}/deactivate` | Admin | — | `200 Service` |
| POST | `/api/v1/services/{service_id}/reactivate` | Admin | — | `200 Service` |

Regras:
- `estimated_duration_minutes` > 0 e preços >= 0. `include_inactive=true` é permitido somente ao
  Admin; Atendente solicitando inativos na listagem recebe `403 FORBIDDEN`. Consulta por ID e
  históricos podem resolver serviços inativos para leitura, mas serviços inativos são rejeitados
  em novos agendamentos e vendas (`422 INACTIVE_REFERENCE`).
- A listagem padrão exclui inativos; o Atendente precisa do catálogo ativo para agenda e PDV.
- Sem exclusão física (`DELETE` retorna `405`).

## Endpoints de Agenda

### `POST /api/v1/appointments`
- Papéis: Admin, Atendente.
- Requisição:
  ```json
  {
    "tutor_id": "uuid",
    "pet_id": "uuid",
    "service_id": "uuid",
    "professional_id": "uuid",
    "start_at": "2026-12-25T10:00:00-03:00",
    "notes": "Pet ansioso"
  }
  ```
- Validações: todos os registros referenciados devem existir no tenant do chamador; tutor, pet,
  serviço e profissional devem estar ativos; o profissional deve ter papel `professional`; o pet
  deve pertencer ao tutor; `start_at` deve ter timezone. O servidor copia `duration_minutes` de
  `estimated_duration_minutes` do serviço. Referências inexistentes/de outro tenant retornam
  `404`; inativas retornam `422 INACTIVE_REFERENCE`; pet de outro tutor ou profissional com papel
  inválido retorna `422 VALIDATION_ERROR`.
- Sucesso: `201 Appointment` com status `agendado`.
- Erros:
  - `409 APPOINTMENT_CONFLICT` quando o profissional já possui outro agendamento com status
    diferente de `cancelado` e intervalo sobreposto a
    `[start_at, start_at + duration_minutes)`. Limites que apenas se tocam não são conflito. A
    mensagem em pt-BR identifica o profissional e o horário em conflito.
  - Requisições simultâneas conflitantes: o serviço bloqueia a linha do profissional
    (`SELECT ... FOR UPDATE`) antes de verificar e inserir; um agendamento é criado e os demais
    recebem `409 APPOINTMENT_CONFLICT`.
  - `422 VALIDATION_ERROR` para entrada inválida ou referências incompatíveis.

### `GET /api/v1/appointments`
- Papéis: Admin, Atendente, Profissional (restrito).
- Query: `date?` (`YYYY-MM-DD`, padrão hoje no fuso do tenant), `professional_id?`, `status?`,
  `limit`, `offset`.
- Admin/Atendente: qualquer data, profissional ou status; resultados ordenados por `start_at`
  crescente.
- Profissional: somente os próprios atendimentos; `professional_id` deve ser omitido ou igual ao
  próprio id; `date` deve ser a data atual no fuso do tenant (outra data explícita retorna `403
  FORBIDDEN`). A resposta inclui os resumos de pet, tutor e serviço.
- Status inválido ou data malformada retornam `422`.

### `GET /api/v1/appointments/{appointment_id}`
- Papéis: Admin, Atendente, Profissional.
- Admin/Atendente: qualquer agendamento do tenant. Profissional: somente agendamento atribuído a
  si; agendamento do mesmo tenant atribuído a outro profissional retorna `403 FORBIDDEN`.
- Retorna `200 Appointment`; inexistente ou de outro tenant retorna `404`.

### `PATCH /api/v1/appointments/{appointment_id}/status`
- Papéis: Admin, Atendente, Profissional (somente nos próprios atendimentos).
- Requisição: `{"status": "em_atendimento"}`.
- Transições permitidas:
  - `agendado -> em_atendimento`
  - `em_atendimento -> concluido`
  - `agendado -> cancelado` ou `em_atendimento -> cancelado`
  - `concluido` e `cancelado` são terminais; qualquer outra transição retorna `422
    INVALID_STATUS_TRANSITION`.
- Resposta: `200 Appointment`.
- Cancelar libera imediatamente o horário para novos agendamentos (a consulta de sobreposição
  ignora `cancelado`). Não há endpoint de reagendamento no MVP.
- Profissional tentando alterar atendimento de outro profissional do mesmo tenant recebe `403`;
  recurso de outro tenant ou inexistente recebe `404`.

## Endpoints de Produtos, Estoque e PDV

| Método | Caminho | Papéis | Requisição | Sucesso |
|--------|---------|--------|------------|---------|
| POST | `/api/v1/products` | Admin | `{name, sku?, category, price, stock_quantity?, minimum_stock?}` | `201 Product` |
| GET | `/api/v1/products` | Admin, Atendente | `include_inactive?`, `limit`, `offset` | `200` lista paginada de `Product` |
| GET | `/api/v1/products/{product_id}` | Admin, Atendente | — | `200 Product` |
| PATCH | `/api/v1/products/{product_id}` | Admin | opcional `{name, sku, category, price, minimum_stock}` | `200 Product` |
| POST | `/api/v1/products/{product_id}/deactivate` | Admin | — | `200 Product` |
| POST | `/api/v1/products/{product_id}/reactivate` | Admin | — | `200 Product` |
| POST | `/api/v1/products/{product_id}/stock-movements` | Admin | `{movement_type: "entry"\|"adjustment", quantity_delta, reason}` | `201 StockMovement` |
| GET | `/api/v1/products/{product_id}/stock-movements` | Admin | `limit`, `offset` | `200` lista paginada de `StockMovement` |

Regras:
- Criação/edição valida SKU único por tenant (`409 SKU_ALREADY_EXISTS`), preço >= 0, estoque
  mínimo >= 0. `stock_quantity` inicial é definido somente na criação (padrão 0); `PATCH` não pode
  alterar diretamente o estoque. Alterações posteriores ocorrem apenas via movimentações ou
  vendas/cancelamentos. No `PATCH`, `sku` pode ser omitido ou enviado como `null`/vazio para
  limpar o valor.
- `include_inactive=true` na listagem é permitido somente ao Admin (Atendente recebe `403`);
  consulta por ID pode resolver produto inativo para leitura/histórico. Produtos inativos não são
  aceitos em novas vendas nem em novas movimentações manuais (`422 INACTIVE_REFERENCE`).
- `entry` exige `quantity_delta > 0`; `adjustment` exige `quantity_delta != 0`; ambos exigem
  `reason` não vazio. O saldo resultante deve ser >= 0, senão `422 INSUFFICIENT_STOCK` sem gravar
  estoque ou movimentação. Movimentações manuais não geram lançamento financeiro no MVP.
- `GET /stock-movements` retorna o histórico do produto em ordem mais recente primeiro.

### `POST /api/v1/sales`
- Papéis: Admin, Atendente.
- Requisição:
  ```json
  {
    "tutor_id": "uuid",
    "pet_id": "uuid",
    "payment_method": "pix",
    "items": [
      { "item_type": "product", "product_id": "uuid", "quantity": 2 },
      { "item_type": "service", "appointment_id": "uuid" }
    ]
  }
  ```
  `tutor_id` e `pet_id` são opcionais; `pet_id` exige `tutor_id` e o pet deve pertencer ao tutor.
  Para itens de serviço, `quantity` é implicitamente 1 (se enviada, deve ser 1). É exigido ao
  menos um item; referências duplicadas na mesma venda (mesmo produto ou mesmo agendamento) são
  rejeitadas com `422 VALIDATION_ERROR`. Preços e totais enviados pelo cliente são rejeitados.
- Regras de associação: se `tutor_id`/`pet_id` forem enviados junto com itens de serviço, todos os
  agendamentos devem pertencer a esse par. Se não forem enviados, o cabeçalho da venda pode ficar
  nulo quando houver serviços de pets/tutores diferentes; cada item de serviço herda tutor/pet do
  próprio agendamento para o histórico.
- Comportamento no servidor (uma única transação):
  - Valida que todas as referências existem no tenant; referências inexistentes/de outro tenant
    retornam `404`. Tutor/pet informados, produtos, serviços e profissionais envolvidos devem
    estar ativos (`422 INACTIVE_REFERENCE`).
  - Item de produto: produto ativo do tenant, quantidade inteira > 0 e estoque suficiente.
  - Item de serviço: agendamento `concluido` do tenant, serviço ativo, tutor/pet do agendamento
    ativos e agendamento ainda não incluído em outra venda com status `finalizada`. Venda
    `cancelada` não bloqueia nova venda, pois deixa de ser finalizada.
  - Bloqueia em ordem determinística os produtos e agendamentos referenciados, garantindo que
    vendas concorrentes não vendam o mesmo agendamento nem reduzam estoque abaixo de zero.
  - Calcula o preço unitário do produto pelo preço atual do catálogo e o do serviço pelo preço
    atual do catálogo para o porte do pet no momento da finalização; calcula subtotais e total com
    aritmética decimal exata.
  - Insere a venda `finalizada`, os itens com snapshots de descrição/preço/subtotal, baixa o
    estoque dos produtos, grava movimentações `sale_out` e cria um lançamento `revenue` igual ao
    total; faz commit somente ao final.
- Sucesso: `201 Sale`.
- Erros: `422 VALIDATION_ERROR` (itens vazios, quantidade inválida, referência incompatível),
  `422 INSUFFICIENT_STOCK`, `422 INACTIVE_REFERENCE`, `422 SERVICE_ALREADY_SOLD`. Qualquer falha
  faz rollback total: não persiste estoque, movimentação, venda, item ou receita parcial.

### `GET /api/v1/sales/{sale_id}`
- Papéis: Admin, Atendente.
- Retorna `200 Sale` com itens, para vendas `finalizada` ou `cancelada`; venda de outro tenant ou
  inexistente retorna `404`.

### `POST /api/v1/sales/{sale_id}/cancel`
- Papéis: Admin somente (Atendente/Profissional recebem `403 FORBIDDEN`).
- Requisição: sem corpo e sem opção de cancelamento parcial. Corpo JSON malformado retorna `400
  BAD_REQUEST`; qualquer corpo JSON, inclusive `{}`, ou parâmetro de query adicional retorna `422
  VALIDATION_ERROR`.
- Comportamento (uma única transação): bloqueia a venda e os produtos referenciados; exige venda
  do tenant e `status = "finalizada"`; altera status para `cancelada`, grava `cancelled_at` e
  `cancelled_by_user_id`; para cada item de produto cria movimentação `sale_return` e devolve a
  quantidade ao estoque; cria um lançamento `reversal` de valor igual ao total da venda,
  vinculado à venda original. Venda e itens originais permanecem persistidos e visíveis.
- Sucesso: `200 Sale` com status `cancelada`.
- Erros: `409 SALE_ALREADY_CANCELLED` em cancelamento repetido (inclusive concorrente), sem novas
  movimentações ou estornos; `404` se a venda não existir no tenant; `403` para não Admin.

## Endpoints Financeiros (somente Admin)

### `POST /api/v1/financial/expenses`
- Requisição: `{"description": "Energia elétrica", "category": "Utilidades", "amount": "240.00", "date": "2026-12-25"}`.
  `description` (até 255 caracteres) e `category` (até 80 caracteres) são obrigatórios e não
  vazios; campos extras são rejeitados.
- `amount` é string decimal > 0 com duas casas; `date` é data local do negócio, convertida para
  `occurred_at` à meia-noite local do fuso do tenant e armazenada em UTC.
- Resposta: `201 FinancialEntry` (`entry_type = "expense"`).
- Erros: validação retorna `422 VALIDATION_ERROR`; não há endpoints de edição/exclusão no MVP
  (`PATCH`/`DELETE` em `/api/v1/financial/expenses` retornam `405 METHOD_NOT_ALLOWED`).

### `GET /api/v1/financial/entries`
- Query: `start_date=YYYY-MM-DD&end_date=YYYY-MM-DD` (ambas obrigatórias, datas locais inclusivas
  no fuso do tenant), `entry_type?` (`revenue`, `reversal` ou `expense`), `limit`, `offset`.
- Resposta `200`: lista paginada de `FinancialEntry`, ordenada por `occurred_at` e `created_at`
  mais recentes primeiro, permitindo consultar receitas, estornos e despesas do período.
- Erros: `422 INVALID_PERIOD` se `start_date > end_date`; `422 VALIDATION_ERROR` para tipo/data
  inválidos.

### `GET /api/v1/financial/summary`
- Query: `start_date=YYYY-MM-DD&end_date=YYYY-MM-DD` (ambas obrigatórias, datas locais inclusivas
  no fuso do tenant).
- Resposta `200`:
  ```json
  {
    "start_date": "2026-12-01",
    "end_date": "2026-12-31",
    "total_revenue": "1050.00",
    "total_expense": "240.00",
    "balance": "810.00"
  }
  ```
- `total_revenue = SUM(revenue) - SUM(reversal)`; `total_expense = SUM(expense)`; `balance =
  total_revenue - total_expense`; strings decimais exatas com duas casas. Período vazio retorna
  `"0.00"` em todos os totais. `start_date > end_date` retorna `422 INVALID_PERIOD`. Datas são
  convertidas para limites UTC semiabertos usando o fuso do tenant.

## Matriz de Papéis e Permissões

| Capacidade | Admin | Atendente | Profissional |
|------------|-------|-----------|--------------|
| Configurações do tenant, usuários e reset de senha | Sim | Não | Não |
| CRUD/inativação/reativação de tutores e pets | Sim | Sim | Não |
| Histórico de tutor/pet | Sim | Sim | Não |
| Criar/editar/desativar/reativar serviços | Sim | Não | Não |
| Ler serviços/produtos para operação | Sim | Sim | Não |
| Agenda: criar, ver tudo, alterar qualquer status | Sim | Sim | Não |
| Agenda: ver apenas os próprios atendimentos do dia e alterar status próprios (perfil Profissional) | — | — | Sim |
| Criar/editar/desativar/reativar produtos | Sim | Não | Não |
| Criar/listar movimentações de estoque | Sim | Não | Não |
| Criar/consultar vendas no PDV | Sim | Sim | Não |
| Cancelar venda finalizada | Sim | Não | Não |
| Despesas, consulta de lançamentos e resumo financeiro | Sim | Não | Não |

## Política de Mudança de Contrato

Qualquer mudança em formatos de requisição/resposta, valores de enumeração, transições de status
ou códigos de erro deste documento DEVE atualizar `data-model.md`, a especificação da feature se o
comportamento mudar e os testes de contrato/integração na mesma entrega. Alterações de
comportamento também DEVEM atualizar a documentação em pt-BR.
