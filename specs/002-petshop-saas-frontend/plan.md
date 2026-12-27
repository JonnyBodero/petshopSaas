# Implementation Plan: Frontend do petshopSaas

**Branch**: `002-petshop-saas-frontend` | **Date**: 2026-12-25 | **Spec**: [spec.md](./spec.md)

## Summary

Implementar o frontend completo do MVP em `frontend/` com React 19, TypeScript, Vite 8, Tailwind
CSS v4 (`@tailwindcss/vite`), `react-router-dom`, `axios` e `lucide-react`, consumindo a API
FastAPI existente em `http://localhost:8000`. A entrega inclui tokens Apple Light/Dark extraídos
das referências locais, tema persistente com `ThemeProvider`/`ThemeToggle`, layout autenticado
responsivo (sidebar desktop + drawer mobile), cliente HTTP com `Authorization` e tratamento de
`401`, autenticação real com bootstrap via `/api/v1/auth/me`, roteamento protegido por perfil,
troca de senha obrigatória/voluntária e as telas de Visão geral, Agenda, Tutores e pets,
Serviços, Produtos e estoque, PDV, Financeiro, Usuários e Configurações.

O domínio do backend e o `docker-compose.yml` não são alterados; o único ajuste fora do frontend
é o `CORSMiddleware` em `backend/app/main.py` para permitir o desenvolvimento em
`http://localhost:5173` e `http://127.0.0.1:5173` (o proxy reverso do Nginx dispensa CORS em
produção). `specs/001-petshop-saas-mvp/` permanece intocado. O serviço `frontend` não é adicionado
ao compose nesta entrega; o trecho pronto está documentado abaixo.

## Technical Context

**Language/Version**: TypeScript 7.1, React 19.3, Vite 8.4, Node 24 (build Docker).

**Primary Dependencies**: `react`, `react-dom`, `react-router-dom` 7, `axios`, `lucide-react`,
`tailwindcss` v4 e `@tailwindcss/vite`; lint com `oxlint`.

**Storage**: `localStorage` para tema (`petshop-theme`), sessão (`petshop-token`,
`petshop-user`, `petshop-must-change-password`, `petshop-tenant-id` extraído do JWT apenas para
inspeção local — nunca enviado) e cache de profissionais para o Atendente
(`petshop-professionals-cache`).

**Testing**: `npm run lint` (Oxlint) e `npm run build` (`tsc -b && vite build`) obrigatórios;
validação funcional em Chromium headless via CDP contra a API real, incluindo auditoria de rede e
viewports mobile.

**Target Platform**: Navegadores modernos em smartphones (320px+), tablets, notebooks, desktops e
ultrawide; produção servida por Nginx em contêiner Linux.

**Project Type**: SPA separada do backend FastAPI.

**Performance Goals**: Build estático otimizado pelo Vite (~471 kB JS / 41 kB CSS, gzip ~139 kB /
8 kB); sem flash de tema incorreto (script inline no `index.html`).

**Constraints**: Sem Bootstrap ou framework CSS concorrente; somente Tailwind v4 + CSS Custom
Properties; alvos de toque ≥44px; sem rolagem horizontal; `min-h-dvh`; acessibilidade básica
(labels, foco visível, `aria-invalid`, `role="alert"`, `prefers-reduced-motion`); pt-BR em toda a
UI; tenant nunca enviado pelo cliente.

**Scale/Scope**: 11 rotas (login, troca de senha e 9 telas do layout autenticado), 3 perfis, 11
módulos de API, layout responsivo e empacotamento Docker/Nginx.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Arquitetura e Multi-tenancy**: O frontend não hardcoda tenant e não envia `tenant_id` em
  header, path, query ou body. O backend deriva o tenant exclusivamente do JWT; o cliente envia
  apenas `Authorization: Bearer <token>`.
- **II. Stack Técnica**: Backend de domínio e `docker-compose.yml` intocados; frontend usa a stack
  solicitada (React + TypeScript + Vite + Tailwind v4 + Nginx), sem dependências supérfluas.
- **III. Padrões de Código e Qualidade**: Identificadores em inglês, textos de UI e mensagens em
  pt-BR, tipagem estrita (`tsc -b`), configuração por variáveis de ambiente (`VITE_API_URL`),
  `.env` fora do versionamento.
- **IV. Testes e Confiabilidade**: Validação de entrada, tratamento explícito de erros HTTP,
  mensagens pt-BR, auditoria de rede e validação ponta a ponta dos três perfis; lint e build
  obrigatórios.
- **V. Simplicidade e Evolução**: Estrutura organizada em `src/api`, `src/contexts`, `src/hooks`,
  `src/components`, `src/pages`, `src/lib` e `src/styles`, com componentes reutilizáveis sem
  abstrações prematuras.

**Resultado**: PASS — sem violações.

## Project Structure

### Documentation (this feature)

```text
specs/002-petshop-saas-frontend/
├── spec.md              # Especificação funcional e critérios de sucesso
├── plan.md              # Este plano (inclui integração Docker Compose)
└── tasks.md             # Roteiro executado e validado
```

### Source Code (repository root)

```text
frontend/
├── .dockerignore
├── .env                 # VITE_API_URL=http://localhost:8000 (não versionado)
├── .env.example
├── Dockerfile           # Multi-stage: node:24-alpine -> nginx
├── nginx.conf           # SPA fallback + healthcheck + cache + proxy opcional
├── index.html           # lang pt-BR, viewport, script anti-FOUC de tema
├── vite.config.ts       # react + tailwindcss plugins, porta 5173
├── README.md
└── src/
    ├── api/
    │   ├── client.ts        # Axios, Authorization, skipAuth, evento 401
    │   ├── errors.ts        # Extração do envelope de erro da API
    │   ├── types.ts         # Paginated, Money, identificadores comuns
    │   ├── auth.ts          # Login, /auth/me, troca de senha, sessão
    │   ├── appointments.ts  # Agenda, transições e rótulos de status
    │   ├── tutors.ts        # Tutores, pets e histórico
    │   ├── services.ts      # Serviços
    │   ├── products.ts      # Produtos, estoque e movimentações
    │   ├── sales.ts         # PDV, venda e cancelamento
    │   ├── financial.ts     # Resumo, lançamentos e despesas
    │   ├── users.ts         # Usuários e reset de senha (Admin)
    │   └── tenant.ts        # Leitura/atualização de nome e fuso
    ├── components/
    │   ├── ThemeToggle.tsx
    │   ├── layout/AppLayout.tsx  # Sidebar, drawer, topbar, AccessDenied
    │   └── ui/
    │       ├── Alert.tsx
    │       ├── Badge.tsx
    │       ├── Button.tsx
    │       ├── ConfirmDialog.tsx
    │       ├── EmptyState.tsx
    │       ├── Form.tsx
    │       ├── LoadingState.tsx
    │       ├── Modal.tsx
    │       ├── PageHeader.tsx
    │       └── Pagination.tsx
    ├── contexts/
    │   ├── theme.ts / ThemeContext.tsx
    │   ├── auth.ts / AuthContext.tsx
    ├── hooks/
    │   ├── useTheme.ts
    │   ├── useAuth.ts
    │   └── useAsyncData.ts
    ├── lib/
    │   └── format.ts       # Moeda, data/hora, telefone, documento, rótulos
    ├── pages/
    │   ├── Login.tsx
    │   ├── ChangePassword.tsx
    │   ├── Dashboard.tsx
    │   ├── Appointments.tsx
    │   ├── Tutors.tsx
    │   ├── Services.tsx
    │   ├── Products.tsx
    │   ├── Sales.tsx
    │   ├── Financial.tsx
    │   ├── Users.tsx
    │   └── Settings.tsx
    ├── styles/tokens.css
    ├── App.tsx
    ├── index.css
    ├── main.tsx
    └── vite-env.d.ts
└── public/
    └── favicon.svg
```

## Decisões Técnicas

### 1. Design System Apple Light/Dark

Fontes locais lidas integralmente:

- `/home/ruth/Downloads/design_system_lib_v1/design_system_lib/apple/design-system-light.html`
- `/home/ruth/Downloads/design_system_lib_v1/design_system_lib/apple/design-system-dark.html`

`frontend/src/styles/tokens.css` separa os tokens em `:root, [data-theme="light"]` e
`[data-theme="dark"]`:

- **Paleta bruta (referência)**: `--black`, `--white`, `--pure-black`, `--light-gray`,
  `--apple-blue`, `--link-blue`, `--link-blue-dark`, `--gray-80`, `--gray-48`,
  `--button-active`, `--filter-bg`, `--dark-surface-1..4`, `--overlay`, `--nav-bg`.
- **Semânticos**: superfícies (`--surface-page`, `--surface-card`, `--surface-input`,
  `--surface-elevated`, `--surface-inverse`), textos (`--text-primary`, `--text-secondary`,
  `--text-tertiary`, `--text-on-accent`, `--text-inverse`, `--text-link`), bordas
  (`--border-subtle`), estados (`--danger`, `--focus-ring`, `--error-ring`) e acento
  (`--accent`).
- **Sombras**: `--shadow-card` (`3px 5px 30px`), `--shadow-focus`, `--shadow-focus-solid`,
  `--shadow-error`.
- **Raios**: `--radius-micro` (5px), `--radius-control` (8px), `--radius-search` (11px),
  `--radius-feature` (12px), `--radius-pill` (980px), `--radius-round` (50%).
- **Tipografia**: `--font-display`, `--font-text`, `--font-mono` e escala real (Display, Heading,
  Title, Subtitle, Body, Body Emphasis, Caption, Micro, Nano).
- **Espaçamento e movimento**: escala 2/4/6/8/10/14/17/20/24px, `--duration-fast: 150ms`,
  `--duration-base: 300ms`, `--ease-standard`, `--blur-nav: 20px`, `--saturate-nav: 180%`.

`frontend/src/index.css` importa Tailwind e os tokens, expõe os semânticos ao Tailwind v4 via
`@theme inline` (cores, fontes e escala tipográfica), aplica `body` com transição suave e define
`prefers-reduced-motion`. O tema de componentes usa superfícies e textos semânticos, garantindo
contraste nos dois modos.

### 2. Tema

- `ThemeProvider` resolve o tema inicial: `localStorage["petshop-theme"]` válido ou
  `matchMedia('(prefers-color-scheme: dark)')`.
- `useEffect` sincroniza `document.documentElement.setAttribute('data-theme', theme)` e persiste a
  escolha; script inline em `index.html` aplica o atributo antes da pintura para evitar FOUC.
- `ThemeToggle` é um botão circular de 44px com `Sun`/`Moon`, presente no login e na topbar
  autenticada.

### 3. Responsividade e acessibilidade

- Mobile-first com classes base e refinamentos em `sm:`, `lg:` e `xl:`.
- Login em coluna única no mobile e duas colunas a partir de `lg`; telas autenticadas usam sidebar
  fixa de 256px em `lg+` e drawer `w-[min(20rem,86vw)]` no mobile.
- `min-h-dvh` nos contêineres principais, `overflow-x: hidden` em `html`/`body`/`#root`, grids e
  tabelas com contêiner rolável interno quando necessário, sem larguras fixas que provoquem
  overflow.
- Todos os botões, links de navegação, inputs, selects e checkboxes usam `min-h-11` (44px) ou
  `size-11`; feedback com `role="alert"`, erros com `aria-invalid`/`aria-describedby`, foco
  visível e diálogos com foco/teclado.
- `@media (prefers-reduced-motion: reduce)` desativa animações/transições.

### 4. Cliente HTTP e tratamento de erros

- `src/api/client.ts`: Axios com `baseURL: import.meta.env.VITE_API_URL` (fallback
  `http://localhost:8000`), timeout 15s e interceptor que injeta **somente**
  `Authorization: Bearer <token>` quando há token. **Nenhum header de tenant é enviado** — o
  backend rejeita `tenant_id` informado pelo cliente e deriva o tenant do JWT.
- `skipAuth: true` suprime `Authorization` (login público e chamadas que não devem herdar sessão).
- Interceptor de resposta: `401` em requisição autenticada limpa as chaves de sessão e dispara
  `window` event `petshop:unauthorized`; `AuthProvider` escuta o evento, zera o usuário e o
  `RequireAuth` redireciona ao login preservando `from`. Erros `401` de login (`skipAuth`) são
  tratados localmente pelo formulário.
- `src/api/errors.ts` prioriza `message` do envelope `{ code, message, errors? }` e mapeia
  `errors[].field/message` para validação de formulários; fallback de rede/timeout em pt-BR.
- Valores monetários trafegam como string decimal com duas casas (`"45.00"`); `start_at` é enviado
  em ISO UTC (`toISOString()`); filtros de data usam `YYYY-MM-DD`.

### 5. Autenticação, sessão e roteamento

- `src/api/auth.ts`: `loginRequest({ email, password })` chama `POST /api/v1/auth/login` com
  `skipAuth` e corpo contendo somente e-mail/senha; `saveSession` guarda token, usuário e
  `must_change_password`; `fetchMe` valida a sessão; `changePasswordRequest` envia senha atual e
  nova senha; `clearSession` remove todas as chaves.
- `AuthProvider`: inicializa a partir do storage, executa `GET /api/v1/auth/me` quando há token
  (bootstrap com loader em tela cheia), atualiza o usuário armazenado e encerra o bootstrap; em
  `401` limpa a sessão.
- `App.tsx`: `PublicOnlyRoute`, `RequireAuth`, `RequireRole` e guarda de `must_change_password`.
  - `/login` é pública; usuário autenticado é redirecionado para `/alterar-senha` (se obrigatório)
    ou para `from` seguro (ou `/`).
  - `/alterar-senha` é autenticada e standalone (fora do `AppLayout`); qualquer outra rota com
    `mustChangePassword=true` redireciona para ela.
  - `from` é validado (apenas path interno iniciando com `/`, sem `//` nem `/login`).
  - Logout explícito marca `loggedOutExplicitly`, evitando que o próximo login seja enviado à rota
    restrita anterior; já uma sessão expirada/`401` preserva `from` para retorno após re-login.
  - `*` redireciona para `/`.
- `ChangePassword`: valida senha atual, nova senha (≥8 caracteres) e confirmação; erro `422` de
  senha atual incorreta exibe `Senha atual incorreta.` sem encerrar a sessão; no sucesso chama
  `refreshUser()`/`markPasswordChanged()` e navega para `/`; no modo voluntário mostra
  `Voltar ao painel`.

### 6. Layout, perfis e telas

`AppLayout` renderiza sidebar desktop, drawer mobile e topbar (tema, usuário, logout). Os itens de
menu são filtrados por `roles` (`NAV_ITEMS`), e rotas sem permissão renderizam `AccessDenied`
(`h1` "Acesso restrito") dentro do layout, sem disparar chamadas restritas.

| Rota | Admin | Atendente | Profissional |
| --- | --- | --- | --- |
| `/` | Visão geral completa + resumo financeiro | Visão geral operacional | Seus atendimentos do dia |
| `/agenda` | Criar/filtrar/status | Criar/filtrar/status (profissionais via cache) | Própria do dia, apenas status |
| `/tutores` | CRUD tutores/pets/histórico | CRUD tutores/pets/histórico | `Acesso restrito` |
| `/servicos` | CRUD + ativar/desativar | Somente leitura | `Acesso restrito` |
| `/produtos` | CRUD + estoque | Somente leitura | `Acesso restrito` |
| `/pdv` | Vender, consultar e cancelar | Vender e consultar (sem cancelar) | `Acesso restrito` |
| `/financeiro` | Resumo, lançamentos e despesa | `Acesso restrito` | `Acesso restrito` |
| `/usuarios` | CRUD, inativos e reset de senha | `Acesso restrito` | `Acesso restrito` |
| `/configuracoes` | Nome e fuso do petshop | `Acesso restrito` | `Acesso restrito` |

Comportamentos específicos:

- **Dashboard**: Admin carrega `/appointments` do dia, resumo financeiro do mês e contagens
  (tutores/serviços/produtos/usuários); Atendente carrega dados operacionais e atalhos permitidos
  sem chamar `/users` nem financeiro; Profissional carrega apenas seus atendimentos do dia e vê
  seção "Meus atendimentos de hoje", sem financeiro/PDV e com atalhos apenas de Visão geral/Agenda.
- **Agenda**: Admin/Atendente criam agendamentos (`date`, `start_at` ISO, tutor, pet, serviço,
  profissional opcional) e filtram por data, status e profissional; transições permitidas
  `agendado → em_atendimento` ("Iniciar atendimento") e `em_atendimento → concluido` ("Concluir"),
  além de cancelamento enquanto aberto; estados terminais não exibem ações. Profissional não vê
  data/filtros/criação e a API já retorna apenas seus atendimentos do dia; ainda pode transicionar
  o status dos próprios atendimentos. `GET /api/v1/users` é exclusivo de Admin; para o Atendente,
  a lista de profissionais ativos é cacheada em `localStorage["petshop-professionals-cache"]`
  quando um Admin abre a agenda, com fallback de exibição por ID quando ausente.
- **Tutores e pets**: busca, paginação, inclusão de inativos, CRUD de tutores e pets, histórico do
  tutor/pet e ativar/desativar.
- **Serviços/Produtos**: Admin gerencia cadastro, preço por porte, ativação e movimentações de
  estoque (`entrada`, `saida`, `ajuste`); Atendente não recebe inativos, não vê botões de gestão e
  consulta catálogo ativo. Produtos exibem saldo, estoque mínimo e badge de estoque baixo.
- **PDV**: Admin/Atendente montam venda com produtos e agendamentos concluídos do dia, escolhem
  forma de pagamento (`pix`, `dinheiro`, `credito`, `debito`), finalizam e exibem recibo; consulta
  por ID; apenas Admin vê `Cancelar venda` para vendas finalizadas, com confirmação e atualização
  de estoque/estorno refletida na API.
- **Financeiro**: filtros de período, cards de receita/despesa/saldo, lançamentos paginados e
  modal de despesa (`descricao`, valor decimal, data).
- **Usuários**: lista paginada com filtro `Incluir usuários inativos`, criação/edição com papel
  (`admin`, `attendant`, `professional`), ativar/desativar, reset de senha que exibe a senha
  temporária uma única vez em alerta e badge `Senha temporária` enquanto
  `must_change_password=true`.
- **Configurações**: edição de `name` e `timezone` do tenant via `PATCH /api/v1/tenant`.

### 7. API e dados

Cada módulo em `src/api/` tipa payloads e respostas do contrato e usa `apiClient`. Não existe
`GET /api/v1/sales`: o PDV cria (`POST /sales`), consulta (`GET /sales/{id}`) e cancela
(`POST /sales/{id}/cancel`). `GET /api/v1/users` é usado apenas por Admin (e pelo próprio usuário
via `/auth/me`). Timestamps e datas são formatados em pt-BR por `src/lib/format.ts`, respeitando o
fuso retornado pela API.

### 8. Dockerização e integração com o docker-compose da raiz

`frontend/Dockerfile`:

1. **Estágio `build`**: `node:24-alpine`, `npm ci`, recebe `ARG VITE_API_URL` (padrão
   `http://localhost:8000`), copia o código e executa `npm run build`.
2. **Estágio final**: `nginx:1.27-alpine`, copia `nginx.conf` para
   `/etc/nginx/conf.d/default.conf` e `dist/` para `/usr/share/nginx/html`, expõe porta 80 e
   define `HEALTHCHECK` em `/healthz`.

`frontend/nginx.conf`:

- `location / { try_files $uri $uri/ /index.html; }` para fallback de SPA.
- `location = /healthz` retorna `200` para healthcheck.
- Cache longo e imutável para `/assets/` e `no-cache` para `index.html`.
- Cabeçalhos de segurança básicos (`X-Content-Type-Options`, `X-Frame-Options`,
  `Referrer-Policy`).
- Bloco `location /api/` comentado, pronto para proxy reverso até `http://api:8000` quando o
  frontend for servido no mesmo domínio da API.

`frontend/.dockerignore`: `node_modules`, `dist`, `.env`, `.env.*`, logs, `.git`, `.DS_Store`,
`README.md` e arquivos de editor.

**Trecho pronto para adicionar ao `docker-compose.yml` da raiz** (não aplicado nesta entrega para
não alterar os serviços existentes do backend):

```yaml
services:
  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
      args:
        VITE_API_URL: ${VITE_API_URL:-http://localhost:8000}
    ports:
      - "${FRONTEND_PORT:-5173}:80"
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "wget", "-qO-", "http://127.0.0.1/healthz"]
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 5s
```

**Modo proxy reverso (opcional)**: no `docker-compose.yml`, ajuste o build arg para
`VITE_API_URL: /` e descomente no `nginx.conf`:

```nginx
location /api/ {
    proxy_pass http://api:8000;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

Nesse modo o navegador chama `/api/v1/...` no mesmo domínio e o Nginx encaminha ao serviço `api`
da rede do Compose, eliminando CORS e a dependência de `localhost` no cliente.

### 9. CORS em desenvolvimento

`backend/app/main.py` registra `CORSMiddleware` permitindo `http://localhost:5173` e
`http://127.0.0.1:5173` (métodos e headers necessários), viabilizando o Vite local apontando para
`http://localhost:8000`. Nenhum outro arquivo do backend, `specs/001-petshop-saas-mvp/` ou serviço
do `docker-compose.yml` foi alterado.

## Validação Executada

Executado em `frontend/`:

```bash
npm run lint
npm run build
```

- `npm run lint`: código de saída 0 (5 avisos não bloqueantes do Oxlint sobre Fast Refresh em
  `Form.tsx`/`AppLayout.tsx`, `set-state-in-effect` em `AppLayout`/`useAsyncData`/`AuthContext` e
  acesso a ref em `useAsyncData`).
- `npm run build`: `tsc -b && vite build` concluído com sucesso (`dist/index.html`,
  CSS de 40,98 kB e JS de 470,77 kB).

Validação funcional em Chromium headless (CDP) contra a API real:

- **Admin**: login real, troca de senha, CRUD/validação de usuários, reset de senha com senha
  temporária exibida uma vez e badge `Senha temporária`, desativar/reativar atendente com
  `Incluir usuários inativos` e conferência via API (`is_active`), configurações (`PATCH /tenant`),
  serviço, produto, movimentação de estoque (+5 → 15), tutor João Tutor, pet Rex, agendamento
  criado/iniciado/concluído, PDV com venda de produto+serviço (R$ 439,80) e cancelamento com
  devolução de estoque/estorno, segunda venda só de produto (R$ 189,90), financeiro com despesa
  R$ 50,00 e resumo final (receita 189,90 / despesa 50,00 / saldo 139,90).
- **Atendente**: senha antiga rejeitada, login com senha temporária forçando `/alterar-senha`,
  deep link bloqueado até a troca, validações locais e erro `Senha atual incorreta.` sem encerrar
  sessão, menu reduzido, criação de agendamento com profissional via cache, gestão de tutores,
  serviços/produtos somente leitura, PDV sem botão de cancelar, `Acesso restrito` em
  `/financeiro`, `/usuarios` e `/configuracoes`, alteração voluntária de senha e logout.
- **Profissional**: login, menu apenas `Visão geral` e `Agenda`, dashboard "Meus atendimentos de
  hoje" sem financeiro/PDV, agenda própria com atendimento concluído e outro agendado,
  `Iniciar atendimento`/`Concluir` refletidos na API (`em_atendimento` → `concluido`), rotas
  restritas com `Acesso restrito`, alteração de senha voluntária e logout.
- **Sessão**: logout explícito leva ao login sem reaproveitar rota anterior; deep link sem sessão
  preserva `from` e retorna após login; token inválido em reload é limpo no bootstrap; `401` em
  sessão SPA limpa `localStorage` e redireciona ao login preservando `from`; tema escuro persiste
  em reload.
- **Rede**: todas as requisições autenticadas levam `Authorization`; login leva somente
  `{ email, password }` sem `Authorization`; nenhuma requisição leva `X-Tenant-Id` ou
  `tenant_id` em header/query/body.
- **Responsividade**: viewports de 320px em todas as rotas e 390px com drawer mobile, sem
  overflow horizontal (`scrollWidth === innerWidth`) e sem controles com alvo de toque <44px;
  drawer fecha ao navegar e pelo botão/backdrop.

## Complexity Tracking

Nenhuma violação à constituição ou complexidade adicional identificada.
