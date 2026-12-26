# Petshop SaaS — Frontend

SPA de gestão para petshops em **React 19 + TypeScript + Vite 8 + Tailwind CSS v4**, com design
system Apple Light/Dark (tokens em `src/styles/tokens.css`), tema claro/escuro persistente, layout
responsivo mobile-first e autenticação integrada à API FastAPI.

A aplicação cobre o fluxo completo do MVP: login, sessão autenticada, troca de senha obrigatória
ou voluntária, visão geral por perfil, agenda de atendimentos, tutores e pets, serviços, produtos
e estoque, PDV, financeiro, usuários e configurações do petshop.

## Configuração

```bash
cp .env.example .env
# VITE_API_URL=http://localhost:8000
```

Em desenvolvimento local, a API precisa liberar CORS para `http://localhost:5173` e
`http://127.0.0.1:5173` (já habilitado em `backend/app/main.py` neste workspace) ou o frontend
deve ser servido com o proxy reverso do Nginx (`VITE_API_URL=/`).

## Scripts

```bash
npm install
npm run dev      # http://localhost:5173
npm run lint     # Oxlint
npm run build    # tsc -b && vite build
npm run preview
```

## Autenticação e sessão

- `POST /api/v1/auth/login` envia somente `{ email, password }`, com `skipAuth` (sem
  `Authorization` e sem headers de sessão antigos).
- Requisições autenticadas recebem apenas `Authorization: Bearer <token>`. O frontend **não
  envia `X-Tenant-Id` nem `tenant_id`** em header, path, query ou body: o tenant ativo é derivado
  exclusivamente do JWT pelo servidor.
- No carregamento, a sessão persistida é validada por `GET /api/v1/auth/me`. Respostas `401`
  limpam a sessão e redirecionam ao login; o destino original é preservado para retorno após
  autenticar (exceto em logout explícito).
- `must_change_password=true` força a rota `/alterar-senha` (fora do layout autenticado) até a
  troca de senha. A rota também fica disponível voluntariamente pelo menu.
- Chaves em `localStorage`: `petshop-token`, `petshop-tenant-id` (extraído do JWT apenas para
  inspeção local, nunca enviado), `petshop-user`, `petshop-must-change-password` e
  `petshop-theme`.

## Perfis e rotas

| Rota | Tela | Admin | Atendente | Profissional |
| --- | --- | :---: | :---: | :---: |
| `/login` | Login (pública) | — | — | — |
| `/alterar-senha` | Alterar senha | Sim | Sim | Sim |
| `/` | Visão geral | Sim | Sim | Sim |
| `/agenda` | Agenda | Sim | Sim | Sim (própria, sem filtros/criação) |
| `/tutores` | Tutores e pets | Sim | Sim | Acesso restrito |
| `/servicos` | Serviços | Sim | Somente leitura | Acesso restrito |
| `/produtos` | Produtos e estoque | Sim | Somente leitura | Acesso restrito |
| `/pdv` | PDV | Sim (vende, consulta e cancela) | Sim (vende e consulta, sem cancelar) | Acesso restrito |
| `/financeiro` | Financeiro | Sim | Acesso restrito | Acesso restrito |
| `/usuarios` | Usuários | Sim | Acesso restrito | Acesso restrito |
| `/configuracoes` | Configurações | Sim | Acesso restrito | Acesso restrito |

Rotas sem permissão renderizam `Acesso restrito` dentro do layout autenticado, sem expor dados.
O profissional vê apenas seus atendimentos do dia na agenda e pode transicionar o status
(`agendado → em_atendimento → concluido`, com cancelamento enquanto aberto). O atendente pode
criar e filtrar agendamentos e usar o cache de profissionais preenchido por um Admin.

## Estrutura

- `src/styles/tokens.css` — tokens Apple Light/Dark (cores, superfícies, textos, bordas, sombras,
  raios, tipografia, espaçamento e movimento).
- `src/index.css` — Tailwind v4 + tokens, `@theme inline`, estilos globais e acessibilidade.
- `src/api/` — cliente Axios (`client.ts`), envelopes de erro (`errors.ts`), tipos e módulos por
  domínio: `auth`, `appointments`, `tutors`, `services`, `products`, `sales`, `financial`, `users`
  e `tenant`.
- `src/contexts/` — `AuthContext`/`auth.ts` (sessão, bootstrap, logout, troca de senha) e
  `ThemeContext`/`theme.ts`.
- `src/hooks/` — `useAuth`, `useTheme` e `useAsyncData` (estado de carregamento/erro/recarga).
- `src/components/layout/AppLayout.tsx` — sidebar desktop, drawer mobile, topbar, tema, usuário,
  logout e `AccessDenied`.
- `src/components/ui/` — Button, Form, Modal, ConfirmDialog, Alert, Badge, EmptyState,
  LoadingState, PageHeader e Pagination.
- `src/pages/` — `Login`, `ChangePassword`, `Dashboard`, `Appointments`, `Tutors`, `Services`,
  `Products`, `Sales`, `Financial`, `Users`, `Settings`.
- `src/lib/format.ts` — formatação pt-BR de moeda, datas/horas, telefone, documentos e rótulos.

Valores monetários trafegam como string decimal com duas casas (`"45.00"`), `start_at` em ISO
UTC/offset (`toISOString()`) e datas de filtro como `YYYY-MM-DD`.

## Docker

```bash
docker build -t petshop-frontend --build-arg VITE_API_URL=http://localhost:8000 ./frontend
docker run --rm -p 5173:80 petshop-frontend
```

O `nginx.conf` inclui fallback de SPA (`try_files $uri $uri/ /index.html;`), healthcheck em
`/healthz`, cache de assets e bloco comentado para proxy reverso de `/api/` até
`http://api:8000`. O trecho de serviço `frontend` para o `docker-compose.yml` da raiz está
documentado em `specs/002-petshop-saas-frontend/plan.md`; o compose e os serviços existentes do
backend não foram alterados.
