---

description: "Task list for frontend implementation"
---

# Tasks: Frontend do petshopSaas

**Input**: [spec.md](./spec.md), [plan.md](./plan.md)

**Prerequisites**: plan.md (required), spec.md (required)

**Tests**: Não há testes automatizados versionados nesta entrega; a validação é feita por lint,
build e verificação funcional em Chromium headless/CDP contra a API real, incluindo auditoria de
rede e viewports mobile.

**Organization**: Tarefas agrupadas por infraestrutura, design system, autenticação/sessão,
roteamento/perfis, telas de domínio e validação final.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Estrutura da spec, documentação e configuração base do projeto.

- [x] T001 Criar `specs/002-petshop-saas-frontend/spec.md`, `plan.md` e `tasks.md` sem alterar `specs/001-petshop-saas-mvp/`
- [x] T002 Configurar `frontend/vite.config.ts` com `@vitejs/plugin-react`, `@tailwindcss/vite` e porta `5173`
- [x] T003 Criar `frontend/.env.example` e `frontend/.env` com `VITE_API_URL=http://localhost:8000`
- [x] T004 Ajustar `frontend/index.html` (`lang="pt-BR"`, viewport, título, fonte Inter e script anti-FOUC de tema)
- [x] T005 Criar `frontend/.dockerignore` e remover artefatos boilerplate não utilizados do template Vite

---

## Phase 2: Design System e Tema

**Purpose**: Tokens, tema persistente e componentes visuais reutilizáveis.

- [x] T006 [US5] Extrair tokens Apple Light/Dark para `frontend/src/styles/tokens.css` com `:root, [data-theme="light"]` e `[data-theme="dark"]`
- [x] T007 [US5] Configurar `frontend/src/index.css` com Tailwind v4, `@theme inline`, estilos globais, transição suave e `prefers-reduced-motion`
- [x] T008 [US5] Criar `frontend/src/contexts/theme.ts` e `ThemeContext.tsx` (prefers-color-scheme, persistência e `data-theme`)
- [x] T009 [US5] Criar `frontend/src/hooks/useTheme.ts` e `ThemeToggle.tsx` com `Sun`/`Moon` e alvo de toque de 44px
- [x] T010 [US5] Criar componentes UI reutilizáveis em `frontend/src/components/ui/` (`Button`, `Form`, `Modal`, `ConfirmDialog`, `Alert`, `Badge`, `EmptyState`, `LoadingState`, `PageHeader`, `Pagination`)

---

## Phase 3: Cliente HTTP, Autenticação e Sessão

**Purpose**: Integração segura com a API, login real, persistência e troca de senha.

- [x] T011 [US6] Criar `frontend/src/api/client.ts` com Axios, `VITE_API_URL`, timeout e injeção apenas de `Authorization: Bearer <token>` (sem `X-Tenant-Id` nem tenant em header/query/body)
- [x] T012 [US6] Implementar `skipAuth` no cliente para suprimir `Authorization` em endpoints públicos e interceptor de `401` que limpa a sessão e dispara `petshop:unauthorized`
- [x] T013 [US6] Criar `frontend/src/api/errors.ts` e `types.ts` para envelope de erro, paginação e valores monetários em string decimal
- [x] T014 [US1] Criar `frontend/src/api/auth.ts` com `loginRequest` (`POST /api/v1/auth/login` somente `{ email, password }`), `fetchMe`, `changePasswordRequest` e persistência de sessão
- [x] T015 [US1] Criar `AuthProvider`/`useAuth` com bootstrap via `GET /api/v1/auth/me`, logout, `refreshUser`, `markPasswordChanged` e limpeza em `401`
- [x] T016 [US1] Implementar `Login.tsx` fiel ao design Apple, com validação local, loading, erros pt-BR, mostrar/ocultar senha e redirecionamento via estado do `AuthProvider`
- [x] T017 [US2] Implementar `ChangePassword.tsx` (standalone autenticada) com validações locais, erro `Senha atual incorreta.` sem encerrar sessão, modo obrigatório e voluntário
- [x] T018 [US1] Corrigir `422 VALIDATION_ERROR` do login garantindo payload somente `{ email, password }` com `skipAuth`, validado com login real

---

## Phase 4: Roteamento, Perfis e Layout

**Purpose**: Proteção de rotas, redirecionamentos e experiência autenticada por perfil.

- [x] T019 [US3] Configurar `react-router-dom` em `App.tsx` com `PublicOnlyRoute`, `RequireAuth`, `RequireRole` e fallback `*`
- [x] T020 [US3] Garantir preservação segura de `from` em deep link/`401` e limpeza em logout explícito (`loggedOutExplicitly`)
- [x] T021 [US2] Forçar `/alterar-senha` quando `must_change_password=true` em login, bootstrap e deep links, liberando o painel após a troca
- [x] T022 [US3] Criar `AppLayout.tsx` com sidebar desktop, drawer mobile, topbar, tema, usuário, logout e `AccessDenied` (`Acesso restrito`)
- [x] T023 [US3] Filtrar menu e rotas por perfil: Admin total; Atendente operacional sem financeiro/usuários/configurações; Profissional apenas visão geral e agenda própria
- [x] T024 [US3] Implementar `Dashboard.tsx` adaptado por perfil (indicadores/resumo admin, operacional atendente, "Meus atendimentos de hoje" profissional) sem chamadas proibidas

---

## Phase 5: Módulos de API e Telas de Domínio

**Purpose**: Operação fim a fim do MVP sobre os contratos existentes.

- [x] T025 [US4] Criar módulos de API tipados: `appointments`, `tutors`, `services`, `products`, `sales`, `financial`, `users`, `tenant`
- [x] T026 [US4] Implementar `Appointments.tsx` com criação/filtros/transições de status, formato de datas e comportamento restrito do Profissional
- [x] T027 [US3] Exclusivo Admin em `GET /users`; cache de profissionais em `localStorage["petshop-professionals-cache"]` para selects do Atendente com fallback por ID
- [x] T028 [US4] Implementar `Tutors.tsx` com busca, paginação, inativos, CRUD de tutores/pets e histórico
- [x] T029 [US4] Implementar `Services.tsx` com CRUD/ativação para Admin e leitura para Atendente
- [x] T030 [US4] Implementar `Products.tsx` com CRUD, ativação, estoque mínimo e movimentações (`entrada`/`saida`/`ajuste`) para Admin e leitura para Atendente
- [x] T031 [US4] Implementar `Sales.tsx` (PDV) com venda de produtos/serviços concluídos, consulta por ID, recibo e cancelamento apenas para Admin
- [x] T032 [US4] Implementar `Financial.tsx` com filtro de período, resumo, lançamentos paginados e registro de despesa
- [x] T033 [US4] Implementar `Users.tsx` com listagem/inativos, CRUD, ativar/desativar, reset de senha com senha temporária exibida uma vez e badge `Senha temporária`
- [x] T034 [US4] Implementar `Settings.tsx` com atualização de nome/fuso via `PATCH /api/v1/tenant` (somente `name` e `timezone`)
- [x] T035 [US5] Garantir layout mobile-first em todas as rotas, alvos de toque ≥44px, `min-h-dvh`, ausência de rolagem horizontal e feedback pt-BR

---

## Phase 6: Dockerização e Qualidade

**Purpose**: Build de produção em contêiner Nginx e validação completa.

- [x] T036 [US6] Criar `frontend/Dockerfile` multi-stage (Node build + Nginx runtime) e `frontend/nginx.conf` com fallback SPA, healthcheck e proxy opcional
- [x] T037 [US6] Documentar no `plan.md` o trecho do serviço `frontend` para o `docker-compose.yml` sem alterar serviços existentes
- [x] T038 [US6] Habilitar `CORSMiddleware` em `backend/app/main.py` para as origens locais de desenvolvimento (`localhost:5173` e `127.0.0.1:5173`)
- [x] T039 [US6] Executar `npm run lint` em `frontend/` (código 0; apenas avisos não bloqueantes) e `npm run build` (`tsc -b && vite build`) com sucesso
- [x] T040 [US6] Auditar rede no navegador: `Authorization` presente em rotas autenticadas, ausente no login; nenhum `X-Tenant-Id`/`tenant_id` em header/query/body

---

## Phase 7: Validação Funcional e Documentação

**Purpose**: Comprovar os fluxos dos três perfis, sessão, tema e responsividade.

- [x] T041 [US4] Validar Admin ponta a ponta: usuários, reset de senha, configurações, serviço, produto/estoque, tutor/pet, agendamento, PDV (venda/cancelamento/estoque/estorno) e financeiro
- [x] T042 [US3] Validar Atendente: senha temporária obrigatória, troca de senha, menu reduzido, agenda com cache, tutores editáveis, catálogo somente leitura, PDV sem cancelamento e rotas restritas
- [x] T043 [US3] Validar Profissional: menu reduzido, dashboard próprio, agenda do dia sem filtros/criação, transições de status e rotas restritas
- [x] T044 [US3] Validar desativar/reativar atendente com `Incluir usuários inativos` e conferência de `is_active` na API e bloqueio de login inativo
- [x] T045 [US1] Validar logout explícito sem reaproveitar rota anterior, deep link preservado, token inválido no bootstrap e `401` em sessão SPA
- [x] T046 [US5] Validar persistência de tema claro/escuro após reload e ausência de FOUC
- [x] T047 [US5] Validar 320px em todas as rotas e 390px com drawer mobile: sem overflow horizontal `scrollWidth === innerWidth` e controles ≥44px
- [x] T048 Atualizar `frontend/README.md`, `specs/002-petshop-saas-frontend/spec.md`, `plan.md` e `tasks.md` refletindo rotas, perfis, fluxos e ausência de `X-Tenant-Id`
- [x] T049 Reexecutar `npm run lint` e `npm run build` finais após os ajustes de documentação/código
