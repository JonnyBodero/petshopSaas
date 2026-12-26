# Petshop SaaS — Frontend

Base do frontend em **React 19 + TypeScript + Vite 8 + Tailwind CSS v4**, com design system
inspirado no Apple Light/Dark (tokens em `src/styles/tokens.css`), tema persistente,
layout responsivo mobile-first e tela de login integrada ao endpoint
`POST /api/v1/auth/login` da API FastAPI.

## Configuração

```bash
cp .env.example .env
# VITE_API_URL=http://localhost:8000
```

## Scripts

```bash
npm install
npm run dev      # http://localhost:5173
npm run lint     # Oxlint
npm run build    # tsc -b && vite build
npm run preview
```

## Estrutura

- `src/styles/tokens.css` — tokens Apple Light/Dark (cores, superfícies, textos, bordas,
  sombras, raios, tipografia, espaçamento e movimento).
- `src/index.css` — Tailwind v4 + tokens, `@theme inline`, estilos globais e acessibilidade.
- `src/contexts/ThemeContext.tsx` — tema `light | dark`, `localStorage["petshop-theme"]`,
  `prefers-color-scheme` e `data-theme` no `<html>`.
- `src/components/ThemeToggle.tsx` — alternância de tema com ícones `Sun`/`Moon`.
- `src/api/client.ts` — Axios com `VITE_API_URL` e interceptor `Authorization`/`X-Tenant-Id`.
- `src/api/auth.ts` — login, tipos do contrato e persistência de sessão.
- `src/pages/Login.tsx` — tela de login responsiva com `ThemeToggle` no formulário.

## Docker

```bash
docker build -t petshop-frontend --build-arg VITE_API_URL=http://localhost:8000 ./frontend
docker run --rm -p 5173:80 petshop-frontend
```

O `nginx.conf` inclui fallback de SPA (`try_files $uri $uri/ /index.html;`), healthcheck em
`/healthz` e bloco comentado para proxy reverso de `/api/` até `http://api:8000`. O trecho de
serviço `frontend` para o `docker-compose.yml` da raiz está documentado em
`specs/002-petshop-saas-frontend/plan.md`.

> **CORS**: ao chamar `http://localhost:8000` diretamente do navegador em
> `http://localhost:5173`, a API precisa permitir essa origem (`CORSMiddleware`) ou o frontend
> deve ser servido com o proxy reverso do Nginx (`VITE_API_URL=/`).
