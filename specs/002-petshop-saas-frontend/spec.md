# Feature Specification: Frontend do petshopSaas

**Feature Branch**: `002-petshop-saas-frontend`

**Created**: 2026-12-25

**Status**: Implementado

**Input**: Frontend em React + TypeScript + Vite + Tailwind CSS v4 para consumir a API FastAPI do
petshopSaas em `http://localhost:8000`, com design system Apple Light/Dark, responsividade total,
cliente HTTP autenticado, fluxo completo de login/sessão, telas de domínio do MVP e dockerização
com Nginx.

## Contexto e Escopo

Esta é uma spec paralela e independente do backend já concluído em `specs/001-petshop-saas-mvp/`.
O backend não é reaberto; seus contratos são usados como referência para o consumo da API. Esta
entrega cobre o frontend completo do MVP: design system, tema claro/escuro, layout responsivo,
cliente HTTP, autenticação real com sessão persistente e controle de acesso por perfil, troca de
senha obrigatória/voluntária e as telas de visão geral, agenda, tutores e pets, serviços,
produtos e estoque, PDV, financeiro, usuários e configurações, além do empacotamento Docker/Nginx.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Autenticar-se e acessar uma área autenticada funcional (Priority: P1)

Um usuário abre o frontend em qualquer dispositivo, alterna entre tema claro e escuro no
formulário de login e informa e-mail e senha para autenticar-se na API. Credenciais válidas
encerram a tela de login e abrem a área autenticada com links e funcionalidades liberados para
o seu perfil.

**Why this priority**: Sem login real e navegação autenticada não há ponto de entrada nem forma de
usar o produto.

**Independent Test**: Enviar credenciais inválidas e válidas, recarregar a página e confirmar a
validação de sessão por `/api/v1/auth/me`, o redirecionamento para o painel e a presença do token
no `localStorage`.

**Acceptance Scenarios**:

1. **Given** credenciais válidas, **When** o usuário envia o formulário, **Then** o frontend chama
   `POST /api/v1/auth/login` somente com `{ email, password }`, armazena token e usuário, fecha o
   login e abre o destino original (ou `/`).
2. **Given** credenciais inválidas, **When** o usuário envia o formulário, **Then** a mensagem
   pt-BR da API (`E-mail ou senha inválidos.`) é exibida em alerta acessível e o botão volta ao
   estado normal, sem limpar outros dados nem travar o formulário.
3. **Given** campos vazios ou e-mail com formato inválido, **When** o usuário tenta enviar,
   **Then** a requisição não é disparada e os erros aparecem junto aos campos.
4. **Given** token persistido válido, **When** a aplicação é recarregada, **Then** a sessão é
   confirmada por `GET /api/v1/auth/me` e o usuário permanece autenticado.
5. **Given** token inválido/expirado no bootstrap ou uma resposta `401` em rota autenticada,
   **When** a API responde, **Then** a sessão é limpa e o usuário é levado ao login preservando o
   destino original para depois do novo login.
6. **Given** logout explícito, **When** o usuário aciona `Sair da conta`, **Then** a sessão é
   limpa, o login é exibido sem erro e o próximo login abre o painel (`/`), sem reaproveitar a
   rota restrita anterior.

---

### User Story 2 - Trocar senha e cumprir senha temporária (Priority: P1)

Um usuário com senha temporária (`must_change_password=true`) é obrigado a definir uma nova
senha antes de acessar o painel; qualquer usuário autenticado também pode alterar a senha
voluntariamente.

**Why this priority**: O backend exige a troca para concluir o primeiro acesso e para senhas
redefinidas por um Admin.

**Independent Test**: Fazer login com senha temporária, confirmar o bloqueio de rotas até
`/alterar-senha`, validar erros locais e da API e concluir a troca liberando o painel.

**Acceptance Scenarios**:

1. **Given** login com `must_change_password=true`, **When** a autenticação conclui, **Then** o
   usuário é redirecionado para `/alterar-senha` sem o layout autenticado e qualquer tentativa de
   acessar outra rota é redirecionada de volta (inclusive em deep link/recarregamento).
2. **Given** senha atual incorreta, **When** a API responde `422`, **Then** a mensagem `Senha atual
   incorreta.` é exibida, a sessão permanece ativa e o usuário pode corrigir.
3. **Given** nova senha com menos de 8 caracteres ou confirmação divergente, **When** o usuário
   tenta enviar, **Then** os erros locais são exibidos sem chamada à API.
4. **Given** troca válida, **When** a API confirma, **Then** o estado de senha temporária é
   atualizado, o painel é liberado e a senha antiga deixa de autenticar.
5. **Given** usuário sem senha temporária, **When** acessa `Alterar senha` no menu, **Then** a
   mesma tela aparece com `Voltar ao painel` em vez de `Sair da conta`.

---

### User Story 3 - Navegar e operar conforme o perfil (Priority: P2)

Admin, Atendente e Profissional veem menus e funcionalidades compatíveis com suas permissões.
Rotas sem permissão exibem `Acesso restrito` dentro do layout, sem expor dados.

**Why this priority**: O controle de acesso por perfil é parte central do produto multi-tenant e
precisa ser consistente entre navegação, ações e API.

**Independent Test**: Autenticar com cada perfil e verificar menu, telas, ações disponíveis e
bloqueio de rotas restritas.

**Acceptance Scenarios**:

1. **Given** perfil Admin, **When** autenticado, **Then** acessa todas as rotas e gerencia
   usuários, tenant, serviços, produtos/estoque, agenda, tutores/pets, PDV (incluindo
   cancelamento) e financeiro.
2. **Given** perfil Atendente, **When** autenticado, **Then** vê apenas `Visão geral, Agenda,
   Tutores e pets, Serviços, Produtos e estoque, PDV`; gerencia agenda e tutores/pets, registra e
   consulta vendas no PDV (sem cancelar), mas Serviços e Produtos são somente leitura e
   `/financeiro`, `/usuarios` e `/configuracoes` exibem `Acesso restrito`.
3. **Given** perfil Profissional, **When** autenticado, **Then** vê apenas `Visão geral, Agenda`
   e dados dos próprios atendimentos do dia; pode transicionar o status dos próprios
   atendimentos, sem criar/filtrar agendamentos, e as demais rotas exibem `Acesso restrito`.
4. **Given** rota protegida acessada por URL direta sem permissão, **When** a página renderiza,
   **Then** nenhum dado restrito é solicitado/exibido e `Acesso restrito` aparece no layout.
5. **Given** sessão expirada durante uma ação autenticada, **When** a API responde `401`, **Then**
   a sessão é limpa, o login abre preservando `from` e o retorno ocorre após novo login.

---

### User Story 4 - Operar o petshop nas telas de domínio (Priority: P2)

Admin e Atendente executam as rotinas diárias pelo frontend: visão geral, agenda, tutores/pets,
serviços, produtos/estoque, PDV, financeiro, usuários e configurações.

**Why this priority**: É a operação fim a fim do MVP sobre a API existente.

**Independent Test**: Criar tutor/pet, serviço, produto, movimentar estoque, agendar e concluir
atendimento, finalizar/cancelar venda, lançar despesa e conferir resumos e contadores.

**Acceptance Scenarios**:

1. **Given** Admin na visão geral, **When** carrega, **Then** vê indicadores, resumo financeiro do
   mês, agenda de hoje e atalhos; Atendente vê indicadores operacionais e atalhos permitidos;
   Profissional vê apenas seus atendimentos do dia, sem financeiro/PDV.
2. **Given** Admin ou Atendente na agenda, **When** cria/filtra/atualiza um agendamento, **Then**
   datas e `start_at` seguem os formatos do contrato (`YYYY-MM-DD`, ISO UTC) e o status respeita
   `agendado → em_atendimento → concluido` ou cancelamento.
3. **Given** Admin ou Atendente em Tutores e pets, **When** cria/edita/desativa/reativa tutor ou
   pet, **Then** os dados são persistidos e o histórico do tutor/pet pode ser consultado.
4. **Given** Admin em Serviços/Produtos, **When** cria/edita/desativa/reativa itens e registra
   movimentação de estoque (`entrada`, `saida` ou `ajuste`), **Then** saldos, preços em string
   decimal (`"45.00"`) e badges de estoque baixo refletem a API.
5. **Given** Admin ou Atendente no PDV, **When** finaliza uma venda de produto/serviço concluído,
   **Then** o total em string decimal é enviado, a baixa de estoque e o lançamento financeiro
   ocorrem no backend e o recibo é exibido; somente Admin pode cancelar venda finalizada, com
   estorno e devolução de estoque.
6. **Given** Admin no Financeiro, **When** escolhe período, **Then** vê resumo (`receita`,
   `despesa`, `saldo`), lançamentos paginados e pode registrar despesa.
7. **Given** Admin em Usuários, **When** cria/edita/desativa/reativa usuário ou redefine senha,
   **Then** a lista reflete `is_active`/`must_change_password`, a senha temporária é exibida uma
   única vez e o login subsequente exige troca; `Incluir usuários inativos` lista contas inativas.
8. **Given** Admin em Configurações, **When** altera nome e fuso do petshop, **Then** apenas
   `name` e `timezone` são enviados via `PATCH /api/v1/tenant` e o retorno é refletido na tela.

---

### User Story 5 - Interface Apple Light/Dark responsiva e acessível (Priority: P3)

Um usuário acessa login e telas autenticadas em smartphone (a partir de 320px), tablet, notebook,
desktop e ultrawide, alterna o tema e navega por teclado.

**Why this priority**: A fundação visual e responsiva define a qualidade de todas as telas e o uso
em qualquer dispositivo.

**Independent Test**: Redimensionar de 320px a ultrawide, percorrer todas as rotas, abrir/fechar o
drawer mobile, alternar tema e recarregar confirmando persistência, sem overflow horizontal e com
alvos de toque ≥44px.

**Acceptance Scenarios**:

1. **Given** tokens Apple Light/Dark em `tokens.css`, **When** o tema muda, **Then** cores,
   superfícies, textos, bordas, sombras, raios e tipografia são atualizados por CSS Custom
   Properties.
2. **Given** primeira visita sem preferência salva, **When** a aplicação carrega, **Then** o tema
   segue `prefers-color-scheme` e `data-theme` é definido antes da pintura (script anti-FOUC).
3. **Given** tema escolhido, **When** a página é recarregada, **Then** `petshop-theme` e
   `data-theme` preservam a escolha.
4. **Given** viewport de 320px, **When** qualquer rota é exibida, **Then** não há rolagem
   horizontal, `min-h-dvh` é usado e controles interativos têm alvo de toque ≥44px.
5. **Given** viewport mobile (390px), **When** o menu é aberto, **Then** o drawer ocupa largura
   limitada (`min(20rem, 86vw)`), fecha ao navegar ou pelo botão `Fechar menu` e mantém links e
   ações com 44px de altura.
6. **Given** usuário com `prefers-reduced-motion`, **When** interage, **Then** animações e
   transições são reduzidas.

---

### User Story 6 - Cliente HTTP seguro, entrega Docker e qualidade (Priority: P3)

O frontend consome a API por URL configurável, sem enviar tenant pelo cliente, e é entregue em
contêiner Nginx com fallback de SPA.

**Why this priority**: Garante integração consistente, segurança multi-tenant e entrega
reprodutível.

**Independent Test**: Inspecionar requisições de rede, gerar build de produção e validar
`Dockerfile`/`nginx.conf`.

**Acceptance Scenarios**:

1. **Given** `VITE_API_URL=http://localhost:8000`, **When** o cliente HTTP é criado, **Then** todas
   as chamadas usam essa base URL.
2. **Given** token no `localStorage`, **When** uma requisição autenticada é enviada, **Then** o
   header `Authorization: Bearer <token>` é injetado; sem token, o header não é enviado.
3. **Given** login ou chamada com `skipAuth`, **When** a requisição é enviada, **Then**
   `Authorization` está ausente e o login contém apenas `{ email, password }`.
4. **Given** qualquer requisição do frontend, **When** a rede é auditada, **Then** não existe
   `X-Tenant-Id`, `tenant_id`/`tenantId` em header, path, query ou body, nem token em endpoint
   público de login.
5. **Given** rota SPA inexistente no Nginx, **When** o navegador solicita a URL, **Then** o Nginx
   responde `index.html` via `try_files $uri $uri/ /index.html` e `/healthz` retorna `200`.
6. **Given** código-fonte sem erros, **When** `npm run lint` e `npm run build` são executados em
   `frontend/`, **Then** ambos terminam com código de saída 0.

### Edge Cases

- API indisponível, timeout ou erro de rede: mensagem amigável em pt-BR sem travar a tela.
- Envelope de erro `{ code, message, errors?: [{ field, message }] }`: priorizar `message`;
  mapear `errors` por campo quando presentes.
- `401` em login ou em troca de senha não deve ser confundido com sessão expirada quando a ação
  tem tratamento próprio; `401` em rota autenticada limpa a sessão.
- `422` de senha atual incorreta mantém a sessão e exibe erro junto ao campo.
- `localStorage` indisponível ou com JSON inválido: não lançar exceção; sessão/tema usam fallback
  seguro.
- `must_change_password=true`: prioridade absoluta sobre qualquer destino `from`.
- Profissional sem cache de profissionais: agenda opera com os próprios dados do usuário sem
  chamar `GET /api/v1/users`.
- Atendente sem cache de profissionais: select informa que é necessário um Admin preencher o
  cache; não há chamada indevida a `/users`.
- Produto sem estoque suficiente ou venda já cancelada: erro da API exibido em pt-BR.
- Viewport 320px e ultrawide: sem overflow horizontal e composição centralizada.
- Tema inválido em `localStorage`: ignora o valor e usa a preferência do sistema.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O projeto MUST usar React + TypeScript + Vite + Tailwind CSS v4 via
  `@tailwindcss/vite`, sem Bootstrap ou biblioteca de componentes CSS concorrente.
- **FR-002**: `frontend/src/styles/tokens.css` MUST conter tokens extraídos das referências Apple
  Light/Dark em `:root, [data-theme="light"]` e `[data-theme="dark"]`, cobrindo cores, superfícies,
  textos, bordas, sombras, raios e tipografia.
- **FR-003**: `frontend/src/index.css` MUST importar `@import "tailwindcss";` e
  `@import "./styles/tokens.css";`, expor tokens via `@theme inline` e aplicar estilos globais com
  transição suave e `prefers-reduced-motion`.
- **FR-004**: O tema MUST ser gerenciado por `ThemeProvider`/`ThemeContext`, persistido em
  `localStorage["petshop-theme"]`, respeitar `prefers-color-scheme` na primeira visita e
  sincronizar `document.documentElement.dataset.theme`.
- **FR-005**: `ThemeToggle` MUST usar ícones `Sun`/`Moon` do `lucide-react`, ter rótulo acessível
  e alvo de toque de 44px.
- **FR-006**: A interface MUST ser mobile-first e responsiva de 320px a telas ultrawide, sem
  rolagem horizontal, usando `min-h-dvh` e drawer mobile acessível.
- **FR-007**: Botões, links de navegação, inputs, selects, checkboxes e demais controles
  interativos MUST ter alvo de toque de no mínimo 44px de altura/área equivalente.
- **FR-008**: `frontend/index.html` MUST declarar `lang="pt-BR"`, viewport
  `width=device-width, initial-scale=1.0`, título e script anti-FOUC de tema.
- **FR-009**: `frontend/vite.config.ts` MUST configurar `@vitejs/plugin-react`,
  `@tailwindcss/vite` e porta `5173`.
- **FR-010**: `frontend/.env.example` e `frontend/.env` MUST definir
  `VITE_API_URL=http://localhost:8000`.
- **FR-011**: `frontend/src/api/client.ts` MUST criar Axios com `VITE_API_URL` (fallback
  `http://localhost:8000`), timeout e interceptor que injeta apenas
  `Authorization: Bearer <token>` quando houver token. O cliente MUST NOT enviar `X-Tenant-Id`
  nem qualquer campo de tenant.
- **FR-012**: Requisições com `skipAuth: true` MUST suprimir `Authorization`; o interceptor de
  resposta `401` MUST limpar a sessão e emitir `petshop:unauthorized` somente para requisições
  não públicas.
- **FR-013**: `POST /api/v1/auth/login` MUST enviar somente `{ email, password }` e ser chamado com
  `skipAuth: true`; credenciais inválidas exibem `E-mail ou senha inválidos.` sem apagar uma
  sessão de outro contexto indevidamente.
- **FR-014**: `AuthProvider` MUST persistir token, usuário e `must_change_password`, validar a
  sessão por `GET /api/v1/auth/me` no bootstrap e lidar com `401` limpando a sessão.
- **FR-015**: O roteamento com `react-router-dom` MUST proteger rotas autenticadas, redirecionar
  usuários logados para fora de `/login`, preservar `from` seguro apenas quando não houve logout
  explícito e evitar open redirect.
- **FR-016**: Usuários com `must_change_password=true` MUST ser forçados a `/alterar-senha`,
  rota autenticada standalone fora do `AppLayout`, até concluir a troca; após sucesso, o estado é
  atualizado e o painel é liberado.
- **FR-017**: `/alterar-senha` MUST validar senha atual, nova senha (mínimo 8 caracteres) e
  confirmação localmente, chamar `POST /api/v1/auth/change-password`, tratar `Senha atual
  incorreta.` sem encerrar sessão e oferecer `Voltar ao painel` no modo voluntário.
- **FR-018**: `AppLayout` MUST exibir sidebar fixa no desktop, drawer no mobile, topbar com tema,
  usuário e logout, itens de menu filtrados por perfil e `Acesso restrito` para rotas sem
  permissão, sem expor dados restritos.
- **FR-019**: Admin MUST acessar todas as rotas e funcionalidades; Atendente MUST ter acesso a
  visão geral, agenda, tutores/pets, serviços (leitura), produtos (leitura) e PDV (venda/consulta
  sem cancelamento); Profissional MUST ter acesso apenas a visão geral e agenda própria do dia,
  com transição de status dos próprios atendimentos; `/financeiro`, `/usuarios` e
  `/configuracoes` são exclusivos de Admin.
- **FR-020**: A Visão geral MUST adaptar indicadores e atalhos por perfil sem consultar endpoints
  proibidos (ex.: profissional não consulta financeiro nem `/users`).
- **FR-021**: A Agenda MUST listar/criar/filtrar agendamentos para Admin/Atendente, respeitar
  transições `agendado → em_atendimento → concluido` e cancelamento, enviar `start_at` em ISO
  UTC/offset, datas de filtro em `YYYY-MM-DD` e, para Profissional, carregar apenas os próprios
  atendimentos do dia sem filtros/criação.
- **FR-022**: Tutores e pets MUST permitir CRUD de tutores e pets, desativação/reativação e
  consulta de histórico, com validações locais em pt-BR.
- **FR-023**: Serviços, Produtos e estoque MUST permitir gestão completa para Admin e somente
  leitura para Atendente; preços e valores MUST trafegar como string decimal com duas casas e
  movimentações de estoque suportam `entrada`, `saida` e `ajuste`.
- **FR-024**: O PDV MUST montar venda com produtos e/ou serviços concluídos, enviar totais em
  string decimal, exibir recibo, consultar venda por ID e permitir cancelamento apenas para
  Admin, refletindo estorno e devolução de estoque.
- **FR-025**: O Financeiro MUST exibir resumo por período (`receita`, `despesa`, `saldo`) e
  lançamentos paginados, e permitir registro de despesa por Admin.
- **FR-026**: Usuários MUST ser exclusivo de Admin, com listagem paginada, inclusão de inativos,
  criação/edição, desativação/reativação, reset de senha com senha temporária exibida uma única
  vez e badge/estado `must_change_password`.
- **FR-027**: Configurações MUST ser exclusiva de Admin e enviar apenas `name` e `timezone` via
  `PATCH /api/v1/tenant`.
- **FR-028**: Todos os valores monetários MUST trafegar como string decimal com duas casas e
  todas as mensagens de UI/erro MUST estar em pt-BR, com labels, `aria-invalid`, `role="alert"`,
  foco visível e `prefers-reduced-motion`.
- **FR-029**: `frontend/Dockerfile` MUST ser multi-stage (Node build + Nginx runtime),
  `frontend/.dockerignore` MUST excluir `node_modules`, `dist`, `.env`, logs e artefatos locais,
  e `frontend/nginx.conf` MUST servir SPA com fallback, healthcheck `/healthz` e proxy opcional.
- **FR-030**: `specs/002-petshop-saas-frontend/plan.md` MUST documentar a integração Docker e o
  trecho de serviço `frontend` para o `docker-compose.yml` sem alterar os serviços existentes.
- **FR-031**: `npm run lint` e `npm run build` MUST terminar com código 0 em `frontend/`.
- **FR-032**: Nenhum arquivo de `specs/001-petshop-saas-mvp/` MUST ser alterado.

### Key Entities

- **Tema**: `'light' | 'dark'` persistido em `localStorage["petshop-theme"]` e refletido em
  `data-theme`.
- **Sessão**: token JWT (`access_token`), usuário (`id`, `name`, `email`, `role`, `is_active`,
  `must_change_password`) e flag de troca obrigatória persistidos no `localStorage`.
- **Perfis**: `admin`, `attendant`, `professional`.
- **Envelope de Erro**: `{ code, message, errors?: [{ field, message }] }`.
- **Entidades de domínio**: tutor, pet, serviço, produto, movimentação de estoque, agendamento,
  venda, lançamento financeiro e tenant (nome/fuso).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% dos tokens visuais são consumidos via CSS Custom Properties com variantes
  claras e escuras completas; tema persiste após reload e segue o sistema na primeira visita.
- **SC-002**: Nenhuma rota apresenta rolagem horizontal em viewports de 320px a 2560px; drawer
  mobile e todos os controles interativos mantêm alvos de toque ≥44px.
- **SC-003**: `npm run lint` e `npm run build` finalizam com código de saída 0.
- **SC-004**: 100% das requisições autenticadas levam `Authorization`; login não leva
  `Authorization`; nenhuma requisição leva header/query/body de tenant.
- **SC-005**: Os três perfis acessam apenas suas rotas/ações; o profissional não recebe dados
  financeiros nem de usuários e todas as rotas restritas exibem `Acesso restrito`.
- **SC-006**: O build de produção é servido pelo Nginx com fallback de SPA e healthcheck `/healthz`
  respondendo `200`.
- **SC-007**: Fluxos críticos (login, troca de senha obrigatória, CRUD de usuários, agenda,
  tutores/pets, serviços, produtos/estoque, venda/cancelamento, despesa e configurações) são
  validados ponta a ponta contra a API real.

## Assumptions

- A API FastAPI está disponível em `http://localhost:8000` durante o desenvolvimento e segue os
  contratos de `specs/001-petshop-saas-mvp/contracts/api.md`.
- O navegador suporta CSS Custom Properties, `dvh`, `color-mix`, `matchMedia` e `localStorage`;
  fallbacks seguros são aplicados quando `localStorage` falha.
- A fonte Inter é carregada via Google Fonts com fallback para fontes do sistema.
- A URL pública da API é definida em tempo de build (`VITE_API_URL`) ou roteada por proxy reverso
  no Nginx.
- Para desenvolvimento local em `http://127.0.0.1:5173`, o backend precisa permitir CORS para as
  origens locais; o `docker-compose.yml` e seus serviços existentes não são alterados.
- O serviço `frontend` não é adicionado ao `docker-compose.yml` nesta entrega; o trecho pronto
  fica documentado no `plan.md`.

## Fora de Escopo

- Recuperação de senha por e-mail (o login apenas orienta solicitar ao Admin) e autenticação
  multifator.
- Processamento de pagamentos online, emissão fiscal, notificações e relatórios avançados.
- Testes automatizados de UI/E2E versionados (a validação é manual/headless via CDP e scripts
  locais de apoio).
- Alterações em `specs/001-petshop-saas-mvp/` ou nos serviços já prontos do
  `docker-compose.yml`.
