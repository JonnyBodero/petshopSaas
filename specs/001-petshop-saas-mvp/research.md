# Fase 0 — Pesquisa: petshopSaas MVP

**Feature**: `001-petshop-saas-mvp`
**Data**: 2026-12-25
**Entradas**: `specs/001-petshop-saas-mvp/spec.md` e `.specify/memory/constitution.md`

Todos os pontos desconhecidos do Contexto Técnico foram resolvidos; nenhum marcador pendente
de esclarecimento permanece para o planejamento.

## D-001: Runtime e estilo de acesso a dados

- **Decisão**: usar Python 3.12+, FastAPI e SQLAlchemy 2.0 em modo síncrono com o driver
  `psycopg` (v3) para PostgreSQL. Os endpoints FastAPI permanecem síncronos (`def`) e executam no
  threadpool para chamadas bloqueantes ao banco. O modo síncrono é usado de forma consistente em
  todo o projeto.
- **Justificativa**: o MVP tem concorrência moderada (petshops de pequeno e médio porte) e seus
  requisitos críticos são transacionais (finalização de venda, cancelamento, estoque e agenda).
  SQLAlchemy síncrono simplifica transações explícitas, bloqueios de linha, rollback e fixtures
  de teste, alinhado ao princípio de simplicidade da constituição.
- **Alternativas consideradas**:
  - SQLAlchemy assíncrono com `asyncpg`: rejeitado no MVP por adicionar complexidade de testes
    assíncronos, duas APIs de sessão e tratamento de concorrência sem necessidade comprovada de
    throughput.
  - SQL puro ou outro ORM: rejeitado; FastAPI, SQLAlchemy 2.0 e Pydantic v2 são exigidos pela
    constituição.

## D-002: Gerenciamento de dependências e layout do projeto

- **Decisão**: usar `uv`, com `backend/pyproject.toml` e `backend/uv.lock`. O repositório é um
  monorepo simples contendo apenas o serviço `backend/` neste MVP, com `docker-compose.yml` e
  `.env.example` na raiz. Configurações são carregadas com `pydantic-settings` a partir de
  variáveis de ambiente.
- **Justificativa**: a constituição permite uv ou Poetry; uv é rápido, baseado em lockfile e
  funciona dentro do Docker e em testes locais. Uma única pasta `backend/` mantém o projeto
  auditável e deixa espaço para um frontend futuro sem criar multi-pacotes prematuramente.
- **Alternativas consideradas**:
  - Poetry: permitido, mas não agrega capacidade necessária para este MVP de pacote único.
  - Separar em `packages/` ou microserviços: rejeitado por ser abstração prematura.

## D-003: Autenticação, hash de senha e JWT

- **Decisão**:
  - Hash de senha com Argon2id via `pwdlib[argon2]`; nunca armazenar ou registrar senha em texto
    puro.
  - JWT assinado com `PyJWT` usando HS256 e segredo `JWT_SECRET` vindo do ambiente (mínimo de 32
    bytes validado na configuração).
  - Claims do token: `sub` (id do usuário), `tenant_id`, `role` (`admin`, `attendant`,
    `professional`), `iat`, `exp`, `jti`. Validade padrão de 60 minutos, configurável por
    variável de ambiente. Sem refresh token no MVP.
  - A dependência de autenticação carrega o usuário atual do banco usando `sub` e verifica
    existência, `is_active`, correspondência de `tenant_id` e `role`. O campo
    `must_change_password` é lido do banco a cada requisição (não fica congelado no token), para
    que troca de senha e desativação tenham efeito imediato.
  - Login retorna mensagem genérica para e-mail inexistente, senha incorreta ou usuário inativo.
  - Redefinição de senha é exclusiva do Admin do tenant: gera senha temporária forte, armazena
    apenas o hash, marca `must_change_password=true` e devolve a senha temporária uma única vez
    na resposta. Não há envio de e-mail.
  - Enquanto `must_change_password=true`, somente `POST /api/v1/auth/change-password` e
    `GET /api/v1/auth/me` são permitidos; as demais rotas retornam 403 com código
    `PASSWORD_CHANGE_REQUIRED`.
- **Justificativa**: atende ao JWT com `tenant_id` e perfil exigido, à decisão de redefinição
  apenas pelo Admin e evita autorização obsoleta em tokens. Argon2id e PyJWT são opções atuais e
  mantidas para FastAPI.
- **Alternativas consideradas**:
  - `passlib` + bcrypt: rejeitado por atrito de manutenção com versões recentes do bcrypt.
  - Sessões no servidor: rejeitado porque a diretriz técnica pede JWT.
  - Refresh token ou link de recuperação por e-mail: adiados; o MVP não tem integração de e-mail
    nem requisito de refresh.

## D-004: Isolamento multi-tenant

- **Decisão**:
  - `tenant_id` existe em todas as tabelas de domínio (todas exceto `tenants`) e é sempre
    derivado do contexto autenticado (JWT/usuário), nunca de header, query ou body do cliente.
  - Todo método de repositório recebe o contexto de tenant explicitamente. `BaseRepository`
    exige `tenant_id` para obter, listar, filtrar e atualizar; não existe consulta genérica sem
    escopo de tenant exposta aos services.
  - Tabelas de domínio têm restrição única em `(tenant_id, id)` e as FKs entre tabelas usam
    referências compostas `(tenant_id, target_id)` sempre que possível, impedindo vínculos entre
    tenants no próprio banco.
  - Consultas por ID de registro de outro tenant retornam 404 (não 403), sem revelar existência.
    Negação por perfil retorna 403.
  - Endpoints públicos limitam-se a cadastro de tenant, login e health check.
  - Testes de segurança percorrem todos os recursos do tenant e verificam leitura, listagem,
    edição, inativação, cancelamento e filtros sem vazamento entre tenants.
- **Justificativa**: atende ao princípio I e FR-009/FR-034. FKs compostas + escopo obrigatório
  nos repositórios protegem aplicação e banco sem o custo operacional de RLS.
- **Alternativas consideradas**:
  - Row-Level Security do PostgreSQL: defesa em profundidade forte, porém aumenta complexidade de
    migrations, sessão e fixtures; pode ser adicionada depois.
  - Apenas checagem nas rotas: rejeitado; um uso incorreto de service/repositório vazaria dados.
  - Header `X-Tenant-Id` ou slug na URL: rejeitado porque o tenant deve vir do contexto
    autenticado.

## D-005: Identificadores e enumerações

- **Decisão**: chaves primárias `UUID` geradas em Python (`uuid.uuid4`) em todas as entidades.
  Enumerações armazenadas como `VARCHAR` com restrições `CHECK`, validadas por `StrEnum` em
  Python, em vez de enums nativos do PostgreSQL. Identificadores de código, tabelas e colunas em
  inglês. Status de agendamento usam os tokens exatos da especificação: `agendado`,
  `em_atendimento`, `concluido`, `cancelado`; status de venda: `finalizada`, `cancelada`. Demais
  enumerações usam valores em inglês (`admin`, `attendant`, `professional`; `small`, `medium`,
  `large`; `cash`, `pix`, `debit_card`, `credit_card`; `product`, `service`; `entry`,
  `adjustment`, `sale_out`, `sale_return`; `revenue`, `reversal`, `expense`).
- **Justificativa**: UUIDs evitam identificadores sequenciais expostos em SaaS multi-tenant.
  Restrições CHECK evitam dor de migração de enums nativos mantendo validade no banco.
- **Alternativas consideradas**:
  - Inteiros auto-incrementais: mais simples, porém enumeráveis e menos adequados para futura
    importação/distribuição.
  - Enums nativos do PostgreSQL: rejeitados por complexidade extra de migração.

## D-006: Precisão monetária

- **Decisão**: armazenar todo valor monetário em `NUMERIC(12,2)` no PostgreSQL e manipulá-lo como
  `Decimal` no SQLAlchemy e Pydantic. Nunca usar `float` para dinheiro. Preços e totais usam duas
  casas decimais; cálculos arredondam com `ROUND_HALF_UP` para `0.01` apenas quando necessário
  (quantidades são inteiras e não há descontos no MVP, então subtotais são exatos). A API JSON
  representa dinheiro como string decimal com duas casas (ex.: `"129.90"`).
- **Justificativa**: exigido por FR-031 e pelas diretrizes técnicas; strings decimais na API
  preservam precisão entre clientes e testes.
- **Alternativas consideradas**:
  - Centavos inteiros: precisos, mas menos diretos com `Numeric` do SQLAlchemy.
  - Números JSON/floats: rejeitados por erros de arredondamento.

## D-007: Datas, horários e fuso

- **Decisão**:
  - Armazenar timestamps em `TIMESTAMPTZ` normalizados para UTC (timezone da sessão do banco em
    UTC).
  - O fuso do tenant é um identificador IANA (padrão `America/Sao_Paulo`), validado com
    `zoneinfo.ZoneInfo`.
  - Timestamps de entrada devem ser ISO 8601 com timezone (offset ou `Z`); datetimes naive são
    rejeitados e convertidos para UTC ao armazenar.
  - Respostas da API exibem timestamps no fuso configurado do tenant com offset explícito (ex.:
    `2026-12-25T10:00:00-03:00`); o banco armazena UTC.
  - Datas de calendário (filtro de dia da agenda, período financeiro, data de despesa) são
    interpretadas como datas locais do tenant. Filtro por dia e período financeiro inclusivo
    são convertidos para intervalos UTC semiabertos `[inicio_utc, fim_utc)`.
  - Despesa enviada com data `YYYY-MM-DD` é armazenada com `occurred_at` igual à meia-noite
    local dessa data no fuso do tenant convertida para UTC.
- **Justificativa**: atende FR-032 e evita bugs de fronteira de meia-noite local em relatórios.
- **Alternativas consideradas**:
  - Armazenar horário local ou datetime naive: rejeitado; quebra suporte a múltiplos fusos.
  - Responder somente em UTC: possível, mas o MVP não tem frontend e a especificação pede exibição
    no fuso do estabelecimento; devolver ISO com offset mantém armazenamento UTC e API coerente.

## D-008: Inativação lógica e integridade do histórico

- **Decisão**: adicionar `is_active BOOLEAN NOT NULL DEFAULT TRUE` em `users`, `tutors`, `pets`,
  `services` e `products`. Nenhum endpoint exclui fisicamente esses registros. Desativação e
  reativação são ações explícitas: Admin em usuários, serviços e produtos; Admin e Atendente em
  tutores e pets (FR-006/FR-010/FR-012). Listagens padrão excluem inativos; listagens de gestão
  aceitam `include_inactive=true` quando o perfil pode gerenciar/reativar. Históricos e detalhes
  de venda sempre exibem referências inativas. Registros inativos são rejeitados em novos
  agendamentos e vendas. Pelo menos um Admin ativo por tenant é garantido em atualização,
  desativação e mudança de perfil.
- **Justificativa**: implementa a decisão de clarificação e FR-035, preservando histórico sem
  cascatas destrutivas.
- **Alternativas consideradas**:
  - Exclusão física: rejeitada; quebraria referências históricas.
  - Anonimização na exclusão: complexidade desnecessária para o MVP.

## D-009: Regra de conflito de agenda e concorrência

- **Decisão**:
  - Um agendamento ocupa o intervalo semiaberto `[start_at, start_at + duration_minutes)`, onde
    `duration_minutes` é copiado de `estimated_duration_minutes` do serviço no momento do
    agendamento e armazenado no agendamento. O snapshot de duração evita que alterações futuras
    no catálogo desloquem horários já marcados.
  - Dois agendamentos conflitam quando pertencem ao mesmo profissional e seus intervalos se
    sobrepõem, excluindo status `cancelado`. Extremos que apenas se tocam (fim igual ao início do
    outro) não conflitam. Não há intervalo mínimo entre atendimentos no MVP.
  - A criação executa em transação que adquire bloqueio de linha no usuário profissional
    (`SELECT ... FOR UPDATE`) antes de consultar sobreposição e inserir. Tentativas simultâneas
    para o mesmo profissional são serializadas; apenas uma vence.
  - Agendamento cancelado libera imediatamente o horário. Não existe endpoint de reagendamento
    no MVP; seria cancelar + reagendar quando adicionado.
  - Transições de status no service: `agendado -> em_atendimento -> concluido`; `agendado` ou
    `em_atendimento -> cancelado`; `concluido` e `cancelado` terminais.
  - Admin/Atendente veem toda a agenda do tenant e alteram qualquer status; Profissional vê
    apenas os próprios atendimentos do dia atual no fuso do tenant e altera status apenas dos
    próprios.
- **Justificativa**: atende FR-016 a FR-020 e o caso de borda da especificação. Bloqueio de linha
  é mais simples que constraint de exclusão PostgreSQL no MVP e fecha a condição de corrida.
- **Alternativas consideradas**:
  - Checagem apenas na aplicação sem lock: rejeitada; requisições concorrentes poderiam passar.
  - Exclusion constraint com `tstzrange` e `btree_gist`: robusta, mas exige extensão e manutenção
    de índice parcial por status; pode ser defesa em profundidade futura.
  - Congelar preço no agendamento: rejeitado pela clarificação; preço vem do catálogo na venda.

## D-010: Finalização de PDV, preços e concorrência

- **Decisão**:
  - O servidor calcula preços e totais; o cliente envia apenas referências e quantidades.
  - Em uma única transação, o service bloqueia produtos e agendamentos referenciados em ordem
    determinística de id, valida tenant e estado, calcula linhas, persiste venda e itens, baixa
    estoque de produtos, grava movimentações `sale_out` e cria o lançamento `revenue`.
  - Preço unitário de produto é o preço atual do catálogo na finalização; de serviço é o preço
    atual do catálogo para o porte do pet na finalização (conforme clarificação, sem snapshot no
    agendamento). O item de venda guarda preço unitário e subtotal como snapshot imutável.
  - Itens de serviço exigem agendamento `concluido` do mesmo tenant, serviço ativo e ainda não
    incluído em venda `finalizada`; cada agendamento pode aparecer em no máximo uma venda
    finalizada. Quantidade do item de serviço é 1.
  - Itens de produto exigem produto ativo do mesmo tenant e estoque suficiente; estoque
    insuficiente rejeita toda a venda.
  - A venda tem ao menos um item e exatamente uma forma de pagamento (`cash`, `pix`,
    `debit_card`, `credit_card`). `tutor_id`/`pet_id` são opcionais para histórico; `pet_id`
    exige `tutor_id` e o pet deve pertencer a esse tutor. Cada item de serviço herda tutor/pet do
    próprio agendamento (resolvido pelo `appointment_id`); se a venda informar `tutor_id`/`pet_id`
    e houver itens de serviço, todos os agendamentos devem pertencer a esse par. Se o cabeçalho
    não for informado e houver serviços de pets/tutores diferentes, o cabeçalho fica nulo e o
    histórico resolve cada item pelo agendamento.
  - Falha em qualquer etapa faz rollback total: sem estoque, venda, item ou lançamento parcial.
- **Justificativa**: atende FR-023 a FR-028, FR-031 e SC-004/SC-010 resistindo a overselling e
  corridas.
- **Alternativas consideradas**:
  - Calcular total no cliente: rejeitado; adulterável e inconsistente.
  - Chamadas separadas sem transação: rejeitado; quebra atomicidade.
  - Snapshot de preço no agendamento: rejeitado pela clarificação.

## D-011: Cancelamento de venda e estorno financeiro

- **Decisão**:
  - Somente Admin cancela venda finalizada, via ação explícita
    (`POST /api/v1/sales/{sale_id}/cancel`), sem cancelamento parcial e sem corpo de requisição.
  - Em uma transação, bloqueia venda e produtos, verifica `status = finalizada` e tenant, altera
    status para `cancelada` com `cancelled_at` (UTC) e `cancelled_by_user_id`, devolve quantidades
    de produtos via movimentações `sale_return` e cria um lançamento `reversal` de valor igual ao
    total da venda vinculado à venda original.
  - Segunda tentativa de cancelamento retorna 409 `SALE_ALREADY_CANCELLED` sem criar nova
    movimentação ou estorno. Índice único parcial em
    `(tenant_id, source_sale_id, entry_type) WHERE source_sale_id IS NOT NULL` impede duplicar
    receita/estorno por venda.
  - Venda e itens originais permanecem persistidos e visíveis no histórico.
  - Resumo financeiro calcula `total_revenue = SUM(revenue) - SUM(reversal)`, então venda
    cancelada contribui com zero líquido.
- **Justificativa**: atende FR-036, SC-009 e a clarificação de cancelamento com comportamento
  auditável e idempotente.
- **Alternativas consideradas**:
  - Excluir a venda: rejeitado; destrói trilha de auditoria.
  - Cancelamento parcial por item: adiado e fora do escopo do MVP.
  - Lançamento de receita negativa: possível, mas tipo `reversal` separado torna relatórios e
    invariantes mais claros.

## D-012: Lançamentos financeiros e resumo por período

- **Decisão**:
  - `financial_entries` tem `amount` não negativo, `occurred_at` em UTC e tipo: `revenue`
    (automático ligado a venda finalizada), `reversal` (automático ligado a venda cancelada) ou
    `expense` (manual, somente Admin, com descrição, categoria, valor > 0 e data local). Receita e
    estorno podem ser `0.00` caso o total da venda seja zero; despesa exige valor positivo.
  - Lançamentos manuais são imutáveis no MVP: sem endpoint de edição/exclusão. Correções
    futuras usariam novo lançamento; isso resolve a clarificação adiada de forma conservadora.
  - O Admin pode listar lançamentos por período local e filtrar por tipo (`revenue`, `reversal`,
    `expense`), com paginação.
  - Resumo aceita datas locais inclusivas `start_date` e `end_date` no fuso do tenant, rejeita
    `start_date > end_date` com 422, converte o período para limites UTC e retorna
    `total_revenue` (líquido de estornos), `total_expense` e `balance = total_revenue -
    total_expense` como strings decimais. Período vazio retorna `"0.00"`.
- **Justificativa**: atende FR-028 a FR-030, FR-032 e SC-006/SC-009. Imutabilidade evita regras de
  edição não solicitadas e protege relatórios.
- **Alternativas consideradas**:
  - Excluir despesas manualmente: adiado; conflita com simplicidade de auditoria.
  - Somar estornos como despesa: rejeitado; distorceria o total de despesas.

## D-013: Validação, contrato de erro e idioma

- **Decisão**:
  - Schemas Pydantic v2 validam formato, tipos, tamanhos, casas decimais e timezone. Services
    validam regras de negócio e lançam erros de aplicação tipados (`AppError`) com status HTTP,
    código estável e mensagem em pt-BR.
  - Handler global serializa erros como
    `{"code":"VALIDATION_ERROR","message":"Dados inválidos.","errors":[{"field":"name","message":"Campo obrigatório."}]}`
    (`errors` presente em validação de campo e omitido/vazio em erro de negócio). Erros padrão em
    inglês do FastAPI/Pydantic são traduzidos para pt-BR.
  - Status: 201 criação; 200/204 sucesso; 401 não autenticado/token inválido; 403 perfil negado ou
    `PASSWORD_CHANGE_REQUIRED`; 404 recurso inexistente no tenant do chamador; 409 conflito de
    estado/negócio (conflito de agenda, e-mail/SKU duplicado, último Admin, venda já cancelada);
    422 validação de entrada/negócio (estoque insuficiente, transição inválida, referência
    inativa, período inválido). Detalhes internos e stack traces nunca são retornados.
- **Justificativa**: atende FR-033/SC-007 e mantém contratos previsíveis para testes e clientes.
- **Alternativas consideradas**:
  - Vazar erros padrão do FastAPI/Pydantic: rejeitado; mensagens em inglês e detalhes internos.
  - Retornar 403 para ID de outro tenant: rejeitado; 404 não confirma existência.

## D-014: Histórico e busca

- **Decisão**:
  - Históricos de tutor/pet derivam lista cronológica de agendamentos (serviço, status, início,
    valor quando aplicável) e vendas (itens, total, status, data), ordenada do mais recente para
    o mais antigo por padrão.
  - Vendas ligadas a tutor/pet por campo opcional ou herdadas de agendamento aparecem no
    histórico correspondente. Registros inativos referenciados continuam resolvíveis.
  - Busca de tutores usa correspondência parcial case-insensitive (`ILIKE`) em nome, telefone e
    e-mail, com escopo de tenant e paginação `limit`/`offset`; inativos excluídos por padrão.
- **Justificativa**: atende FR-011/FR-013 e mantém busca simples para o volume de pequenos
  petshops.
- **Alternativas consideradas**:
  - Extensões de busca full-text: abstração prematura para o volume do MVP.
  - Tabela de histórico desnormalizada: rejeitada; agendamentos e vendas são a fonte de verdade.

## D-015: Estratégia de testes e banco de testes

- **Decisão**:
  - Usar `pytest` com `TestClient` do FastAPI contra PostgreSQL real de teste iniciado pelo
    Docker Compose; não usar SQLite em testes de integração porque tipos, constraints, timezone e
    locks do PostgreSQL fazem parte dos requisitos.
  - Fixture de sessão roda migrations Alembic em `TEST_DATABASE_URL`; fixture por teste limpa
    tabelas e cria dois tenants com usuários de todos os perfis.
  - Suítes: `tests/unit/` (arredondamento monetário, conversão de fuso, helpers de senha/token,
    regras de transição de status), `tests/integration/` (API + banco para auth, CRUD, agenda, PDV,
    cancelamento, financeiro) e `tests/security/` (matriz de isolamento entre tenants para cada
    recurso e perfil; JWT adulterado/expirado/usuário inativo/troca obrigatória).
  - Testes de concorrência usam múltiplas sessões/threads para agendamento conflitante e operações
    duplicadas de venda/cancelamento, garantindo exatamente um sucesso quando exigido.
  - Todo teste de erro de API verifica mensagem em pt-BR e ausência de detalhes internos.
- **Justificativa**: atende ao princípio IV e verifica comportamento transacional/constraints que
  mocks ou SQLite não detectam.
- **Alternativas consideradas**:
  - SQLite em memória: rejeitado para integração (comportamento diferente de numeric,
    constraints e locking); aceitável apenas para testes unitários puros, se necessário.
  - Testcontainers: adiciona dependência; o banco do Docker Compose já é requisito e é mais
    simples.

## D-016: Container e configuração de runtime

- **Decisão**: `docker-compose.yml` na raiz define `db` (`postgres:15` ou superior) com volume
  nomeado e healthcheck, e `api` construída de `backend/Dockerfile` dependendo de `db` saudável.
  O container da API executa `uv run alembic upgrade head` antes de iniciar
  `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000`. Variáveis vêm de `.env` (ignorado por
  git); `.env.example` documenta `DATABASE_URL`, `JWT_SECRET`, `JWT_TTL_MINUTES` e
  `TEST_DATABASE_URL`. Health endpoint `GET /health` verifica processo e conectividade básica ao
  banco.
- **Justificativa**: atende ao ambiente reproduzível Docker Compose e às regras de segredos da
  constituição.
- **Alternativas consideradas**:
  - PostgreSQL instalado localmente: rejeitado; não reproduzível.
  - Segredos ou defaults fixos no código: rejeitado pela constituição.

## D-017: Versionamento e formatos de resposta da API

- **Decisão**: rotas de aplicação prefixadas com `/api/v1`; `/health` sem versão. Listagens
  retornam `{"items": [...], "total": n, "limit": n, "offset": n}`; recursos únicos e ações
  retornam o objeto do recurso. Dinheiro como string decimal; timestamps ISO 8601 com offset do
  tenant; IDs UUID. Paginação `limit` padrão 50, máximo 100; `offset` padrão 0.
- **Justificativa**: contratos previsíveis e versionáveis para testes e futuro frontend.
- **Alternativas consideradas**:
  - Rotas sem versão: rejeitado; dificulta evolução.
  - Array simples em listagens: rejeitado; perde metadados de paginação.

## Itens adiados trazidos para o planejamento

O limite de 5 perguntas deixou três itens de baixo impacto sem confirmação. O plano os trata de
forma conservadora; podem ser revisitados em nova clarificação se necessário:

1. **Descontos manuais e pagamento dividido**: não implementados no MVP. Cada venda tem uma forma
   de pagamento; preços vêm do catálogo atual; sem campos/endpoints de desconto.
2. **Edição/exclusão de lançamentos financeiros manuais**: não implementada; despesas manuais são
   imutáveis e correções exigiriam novo lançamento (funcionalidade futura).
3. **Intervalo mínimo entre atendimentos e reagendamento**: sem intervalo adicional; conflito
   apenas por sobreposição de intervalos. Reagendamento não exposto no MVP; o caminho suportado é
   cancelar e agendar novamente.
