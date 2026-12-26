# Implementation Plan: Frontend Base do petshopSaas

**Branch**: `002-petshop-saas-frontend` | **Date**: 2026-12-25 | **Spec**: [spec.md](./spec.md)

## Summary

Criar a base do frontend em `frontend/` com React 19, TypeScript, Vite 8 e Tailwind CSS v4
(`@tailwindcss/vite`), consumindo a API FastAPI existente em `http://localhost:8000`. A entrega
extrai os tokens reais dos arquivos locais Apple Light/Dark para CSS Custom Properties, oferece
tema claro/escuro persistente com `ThemeProvider`/`ThemeToggle`, layout de login mobile-first e
totalmente responsivo (smartphone a ultrawide), cliente Axios com interceptor de autenticação e
empacotamento multi-stage Docker com Nginx preparado para SPA e proxy opcional da API.

Nenhum arquivo de `specs/001-petshop-saas-mvp/` ou do backend é alterado. O serviço `frontend`
não é adicionado ao `docker-compose.yml` da raiz nesta entrega; o trecho pronto para uso está
documentado na seção de Dockerização abaixo.

## Technical Context

**Language/Version**: TypeScript 7.1, React 19.3, Vite 8.4, Node 24 (build Docker).

**Primary Dependencies**: `react`, `react-dom`, `react-router-dom` (disponível para evolução),
`axios`, `lucide-react`, `tailwindcss` v4 e `@tailwindcss/vite`; lint com `oxlint`.

**Storage**: `localStorage` do navegador para preferência de tema (`petshop-theme`) e sessão
(`petshop-token`, `petshop-tenant-id`, `petshop-user`, `petshop-must-change-password`).

**Testing**: Validação obrigatória com `npm run lint` (Oxlint) e `npm run build`
(`tsc -b && vite build`). Testes automatizados de UI não fazem parte desta base inicial.

**Target Platform**: Navegadores modernos em smartphones, tablets, notebooks, desktops e telas
ultrawide; produção servida por Nginx em contêiner Linux.

**Project Type**: Aplicação web SPA (frontend separado do backend FastAPI).

**Performance Goals**: Sem meta específica de throughput; foco em carregamento rápido da SPA,
sem flash de tema incorreto (script inline no `index.html`) e build estático otimizado pelo
Vite.

**Constraints**: Sem Bootstrap ou framework CSS concorrente; somente Tailwind v4 + CSS Custom
Properties; alvos de toque mínimos de 44px; sem rolagem horizontal; `min-h-dvh`; acessibilidade
básica (labels, foco visível, `aria-invalid`, `role="alert"`, `prefers-reduced-motion`).

**Scale/Scope**: 1 tela (Login) + infraestrutura de tema, design tokens, cliente HTTP e Docker.
Telas de domínio do MVP ficam para entregas futuras.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Arquitetura e Multi-tenancy**: O frontend não hardcoda tenant; o `tenant_id` é derivado do
  JWT emitido pelo backend e apenas repassado em `X-Tenant-Id` quando existir, sem enviar
  `tenant_id` em corpo/path de operações de domínio.
- **II. Stack Técnica**: Backend intocado; frontend usa stack explicitamente solicitada
  (React + TypeScript + Vite + Tailwind v4 + Nginx). Sem dependências supérfluas.
- **III. Padrões de Código e Qualidade**: Identificadores em inglês, textos de UI e mensagens em
  pt-BR, tipagem estrita (`strict` efetivo via `tsc -b`), configuração por variáveis de ambiente
  (`VITE_API_URL`), `.env` fora do versionamento (ignorado pelo `.gitignore` da raiz).
- **IV. Testes e Confiabilidade**: Validação de entrada, tratamento explícito de erros HTTP e
  mensagens pt-BR; lint e build obrigatórios. Testes de UI não solicitados nesta base.
- **V. Simplicidade e Evolução**: Estrutura mínima em `src/api`, `src/contexts`, `src/hooks`,
  `src/components`, `src/pages` e `src/styles`, sem abstrações prematuras.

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
├── nginx.conf           # SPA fallback + healthcheck + proxy opcional
├── index.html           # lang pt-BR, viewport, script anti-FOUC de tema
├── vite.config.ts       # react + tailwindcss plugins, porta 5173
├── src/
│   ├── api/
│   │   ├── client.ts    # Axios + interceptor Authorization/X-Tenant-Id
│   │   └── auth.ts      # Login, tipos e persistência de sessão
│   ├── components/
│   │   └── ThemeToggle.tsx
│   ├── contexts/
│   │   ├── theme.ts     # Contexto, tipo Theme e chave de storage
│   │   └── ThemeContext.tsx
│   ├── hooks/
│   │   └── useTheme.ts
│   ├── pages/
│   │   └── Login.tsx
│   ├── styles/
│   │   └── tokens.css   # Tokens Apple Light/Dark
│   ├── App.tsx
│   ├── index.css
│   ├── main.tsx
│   └── vite-env.d.ts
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
- **Tipografia**: `--font-display`, `--font-text`, `--font-mono` e escala com tamanhos/pesos/
  line-heights/letter-spacings reais (Display 56/600/1.07/-0.28px; Heading 40/600/1.10/-0.28px;
  Title 28/400/1.14/+0.196px; Subtitle 21/400/1.19/+0.231px; Body 17/400/1.47/-0.374px; Body
  Emphasis 17/600/1.24/-0.374px; Caption 14/400/1.43/-0.224px; Micro 12/400/1.33/-0.12px; Nano
  10/400/1.47/-0.08px).
- **Espaçamento e movimento**: escala 2/4/6/8/10/14/17/20/24px,
  `--duration-fast: 150ms`, `--duration-base: 300ms`, `--ease-standard`, `--blur-nav: 20px`,
  `--saturate-nav: 180%`.

`frontend/src/index.css` importa Tailwind e os tokens, expõe os tokens semânticos ao Tailwind v4
via `@theme inline` (cores, fontes e escala tipográfica) e aplica `body` com `background-color`,
`color`, `font-family`, `letter-spacing` e transição suave de 300ms.

### 2. Tema

- `ThemeProvider` resolve o tema inicial: `localStorage["petshop-theme"]` válido ou
  `matchMedia('(prefers-color-scheme: dark)')`.
- `useEffect` sincroniza `document.documentElement.setAttribute('data-theme', theme)` e persiste a
  escolha.
- Script inline em `index.html` aplica o atributo antes da pintura para evitar FOUC.
- `ThemeToggle` é um botão circular de 44px com `Sun`/`Moon` do `lucide-react`, posicionado dentro
  do `<form>` da tela de Login.

### 3. Responsividade

- Mobile-first com classes base e refinamentos em `sm:`, `lg:` e `xl:`.
- Layout de login em coluna única no mobile (marca compacta + formulário) e duas colunas a partir
  de `lg` (painel editorial Apple à esquerda + card do formulário à direita).
- `min-h-dvh` no contêiner principal, `overflow-x: hidden` em `html`/`body`/`#root`, larguras
  máximas centralizadas (`max-w-5xl`), sem larguras fixas em px que provoquem overflow.
- Inputs, botões, toggle de senha e submit com `min-h-11` (44px) e `size-11` no `ThemeToggle`.
- `@media (prefers-reduced-motion: reduce)` desativa animações/transições.

### 4. Cliente HTTP e Login

- `src/api/client.ts`: instância Axios com `baseURL: import.meta.env.VITE_API_URL` (fallback
  `http://localhost:8000`), `Content-Type: application/json`, timeout de 15s e interceptor de
  requisição que lê `petshop-token` e `petshop-tenant-id` do `localStorage` e define
  `Authorization: Bearer <token>` e `X-Tenant-Id` quando presentes.
- `src/api/auth.ts`: `loginRequest({ email, password })` chama `POST /api/v1/auth/login`, salva
  o token, tenta extrair `tenant_id` do payload JWT (base64url) para `petshop-tenant-id`, salva
  dados do usuário e flag `must_change_password`.
- `src/pages/Login.tsx`: validação local de e-mail/senha, estados de carregamento/erro/sucesso,
  leitura do envelope de erro `{ code, message, errors }`, exibição de mensagem pt-BR, alternância
  de visibilidade da senha, `autoComplete` adequado e foco visível.

> **Pré-requisito de CORS em desenvolvimento**: o backend FastAPI atual (spec 001) não registra
> `CORSMiddleware`. Ao servir o frontend em `http://localhost:5173` e chamar diretamente
> `http://localhost:8000` no navegador, o login exigirá que a API permita a origem do frontend
> (ex.: `http://localhost:5173`) ou que se use o modo proxy reverso do Nginx descrito na seção 5.
> O backend não foi alterado por esta spec, que é independente e paralela à 001.

### 5. Dockerização e integração com o docker-compose da raiz

`frontend/Dockerfile`:

1. **Estágio `build`**: `node:24-alpine`, `npm ci`, recebe `ARG VITE_API_URL` (padrão
   `http://localhost:8000`), copia o código e executa `npm run build`.
2. **Estágio final**: `nginx:1.27-alpine`, copia `nginx.conf` para
   `/etc/nginx/conf.d/default.conf` e `dist/` para `/usr/share/nginx/html`, expõe porta 80 e
   define `HEALTHCHECK` em `/healthz`.

`frontend/nginx.conf`:

- `location / { try_files $uri $uri/ /index.html; }` para fallback de SPA.
- `location = /healthz` retorna `200` para healthcheck.
- Cache longo para assets estáticos com hash e `no-cache` para `index.html`.
- Cabeçalhos de segurança básicos (`X-Content-Type-Options`, `X-Frame-Options`,
  `Referrer-Policy`).
- Bloco `location /api/` comentado, pronto para proxy reverso até `http://api:8000` quando o
  frontend for servido no mesmo domínio da API.

`frontend/.dockerignore`: `node_modules`, `dist`, `.env`, `.env.*`, logs, `.git`, `.DS_Store`,
`README.md` e arquivos de editor.

**Trecho pronto para adicionar ao `docker-compose.yml` da raiz** (não aplicado nesta entrega
para não alterar os serviços existentes do backend):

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

Nesse modo o navegador chama `/api/v1/...` no mesmo domínio e o Nginx encaminha ao serviço
`api` da rede do Compose, eliminando CORS e a dependência de `localhost` no cliente.

### 6. Validação

Executar em `frontend/`:

```bash
npm run lint
npm run build
```

Resultado nesta entrega: `npm run lint` (Oxlint) e `npm run build` (`tsc -b && vite build`)
concluídos com sucesso, sem erros. A tela também foi validada em Chromium headless nos temas
claro/escuro, em viewport mobile de 320px (sem overflow horizontal) e desktop 1440px, incluindo
alternância/persistência de tema e validação local do formulário.

## Complexity Tracking

Nenhuma violação à constituição ou complexidade adicional identificada.
