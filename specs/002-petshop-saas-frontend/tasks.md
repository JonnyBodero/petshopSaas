---

description: "Task list for frontend base implementation"
---

# Tasks: Frontend Base do petshopSaas

**Input**: [spec.md](./spec.md), [plan.md](./plan.md)

**Prerequisites**: plan.md (required), spec.md (required)

**Tests**: Não há tarefas de teste automatizado nesta entrega; a validação é feita por lint,
build e verificação manual dos fluxos descritos na spec.

**Organization**: Tarefas agrupadas por história de usuário (US1, US2, US3) e fase de
infraestrutura.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Estrutura da spec, documentação e configuração base do projeto.

- [x] T001 Criar `specs/002-petshop-saas-frontend/spec.md`, `plan.md` e `tasks.md` sem alterar `specs/001-petshop-saas-mvp/`
- [x] T002 Configurar `frontend/vite.config.ts` com `@vitejs/plugin-react`, `@tailwindcss/vite` e porta `5173`
- [x] T003 Criar `frontend/.env.example` e `frontend/.env` com `VITE_API_URL=http://localhost:8000`
- [x] T004 Ajustar `frontend/index.html` (`lang="pt-BR"`, viewport, título, fonte Inter e script anti-FOUC de tema)
- [x] T005 Criar `frontend/.dockerignore` e remover artefatos boilerplate não utilizados do template Vite

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Design system e cliente HTTP que sustentam todas as histórias.

- [x] T006 [US2] Extrair tokens Apple Light/Dark para `frontend/src/styles/tokens.css` com blocos `:root, [data-theme="light"]` e `[data-theme="dark"]`
- [x] T007 [US2] Configurar `frontend/src/index.css` com imports Tailwind/tokens, `@theme inline`, estilos globais do `body`, transição suave, overflow-x e `prefers-reduced-motion`
- [x] T008 [US1] Criar `frontend/src/contexts/theme.ts` (contexto, tipo e chave `petshop-theme`) e `frontend/src/contexts/ThemeContext.tsx` (prefers-color-scheme, persistência e `data-theme`)
- [x] T009 [US1] Criar `frontend/src/hooks/useTheme.ts` para acesso tipado ao contexto de tema
- [x] T010 [US3] Criar `frontend/src/api/client.ts` com Axios, `VITE_API_URL` e interceptor `Authorization`/`X-Tenant-Id`
- [x] T011 [US3] Criar `frontend/src/api/auth.ts` com tipos do contrato de login, chamada `POST /api/v1/auth/login` e persistência de sessão (`petshop-token`, `petshop-tenant-id`, `petshop-user`)

**Checkpoint**: Tokens, tema e cliente HTTP prontos para a tela de login.

---

## Phase 3: User Story 1 - Login e alternância de tema (Priority: P1) 🎯 MVP

**Goal**: Tela de login funcional com tema claro/escuro persistente e integração real ao endpoint de login.

**Independent Test**: Alternar tema e recarregar a página; validar campos vazios/inválidos; enviar credenciais válidas e inválidas e conferir token/tenant no `localStorage` e feedback visual.

- [x] T012 [US1] Criar `frontend/src/components/ThemeToggle.tsx` com `Sun`/`Moon`, acessível e alvo de toque de 44px
- [x] T013 [US1] Criar `frontend/src/pages/Login.tsx` fiel ao visual Apple Light/Dark, com `ThemeToggle` dentro do `<form>`, campos de e-mail/senha, validação, loading, erros e sucesso
- [x] T014 [US1] Atualizar `frontend/src/App.tsx` para envolver a aplicação com `ThemeProvider` e renderizar `Login`; revisar `frontend/src/main.tsx`
- [x] T015 [US2] Garantir layout responsivo mobile-first (smartphone a ultrawide), `min-h-dvh`, áreas de toque ≥44px e ausência de rolagem horizontal

**Checkpoint**: Tela de login completa e testável independentemente.

---

## Phase 4: User Story 3 - Dockerização e qualidade (Priority: P3)

**Goal**: Build de produção em contêiner Nginx com fallback de SPA e validação de qualidade.

**Independent Test**: Executar `npm run lint` e `npm run build`; revisar `Dockerfile`, `nginx.conf` e o trecho de compose documentado no `plan.md`.

- [x] T016 [US3] Criar `frontend/Dockerfile` multi-stage (Node build + Nginx runtime) e `frontend/nginx.conf` com fallback `try_files $uri $uri/ /index.html;`, healthcheck e proxy opcional
- [x] T017 [US3] Documentar no `specs/002-petshop-saas-frontend/plan.md` o serviço `frontend` pronto para o `docker-compose.yml` da raiz
- [x] T018 Executar `npm run lint` em `frontend/` e corrigir erros
- [x] T019 Executar `npm run build` em `frontend/` e corrigir erros de TypeScript/Vite
