# Feature Specification: Frontend Base do petshopSaas

**Feature Branch**: `002-petshop-saas-frontend`

**Created**: 2026-12-25

**Status**: Implementado

**Input**: Base do frontend em React + TypeScript + Vite + Tailwind CSS v4 para consumir a API FastAPI do petshopSaas em `http://localhost:8000`, com design system Apple Light/Dark extraído de referências locais, responsividade total, cliente HTTP autenticado, tela de login e dockerização com Nginx.

## Contexto e Escopo

Esta é uma spec paralela e independente do backend já concluído em `specs/001-petshop-saas-mvp/`.
O backend não é alterado nem reaberto; seus contratos são usados apenas como referência para o
consumo da API. Esta entrega cobre apenas a fundação do frontend: design system, tema
claro/escuro, layout responsivo, cliente HTTP, tela de login e empacotamento Docker/Nginx.
Telas de domínio (tutores, pets, agenda, serviços, produtos, PDV e financeiro) ficam para
specs futuras.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Acessar a conta com tema claro ou escuro (Priority: P1)

Um usuário do petshop abre o frontend em qualquer dispositivo, alterna entre tema claro e escuro
diretamente no formulário de login e informa e-mail e senha para autenticar-se na API.

**Why this priority**: Sem a tela de login e a base de tema não há ponto de entrada para o
produto nem forma de o usuário escolher a aparência que prefere.

**Independent Test**: Abrir a aplicação, alternar o tema, recarregar a página e confirmar a
persistência da escolha; enviar credenciais válidas e inválidas e observar o feedback e o
armazenamento do token.

**Acceptance Scenarios**:

1. **Given** primeira visita sem preferência salva e sistema operacional em tema escuro, **When**
   a aplicação carrega, **Then** o tema escuro é aplicado e `data-theme="dark"` é definido no
   elemento raiz.
2. **Given** usuário no tema claro, **When** ele aciona o botão de alternância dentro do
   formulário, **Then** o tema muda para escuro, `localStorage["petshop-theme"]` é atualizado e
   a interface transiciona suavemente.
3. **Given** e-mail e senha válidos, **When** o usuário envia o formulário, **Then** o frontend
   chama `POST /api/v1/auth/login`, armazena o token e o `tenant_id` do JWT quando presentes e
   exibe confirmação de sucesso.
4. **Given** credenciais inválidas, **When** o usuário envia o formulário, **Then** a mensagem
   de erro retornada pela API em pt-BR é exibida em um alerta acessível e o botão volta ao estado
   normal.
5. **Given** campos vazios ou e-mail com formato inválido, **When** o usuário tenta enviar,
   **Then** a requisição não é disparada e os erros de validação aparecem junto aos campos.

---

### User Story 2 - Interface Apple Light/Dark responsiva em qualquer mídia (Priority: P2)

Um usuário acessa a tela de login em smartphone, tablet, notebook, desktop ou tela ultrawide e
encontra uma interface fiel ao design system Apple, sem rolagem horizontal e com áreas de toque
confortáveis.

**Why this priority**: A fundação visual e responsiva define a qualidade de todas as telas
futuras e precisa estar correta antes de expandir o produto.

**Independent Test**: Redimensionar a viewport de 320px até telas ultrawide, alternar tema e
navegar por teclado, verificando ausência de rolagem horizontal, legibilidade, foco visível e
alvos de toque com pelo menos 44px de altura.

**Acceptance Scenarios**:

1. **Given** tokens extraídos dos arquivos locais Apple Light e Dark, **When** o tema muda,
   **Then** cores, superfícies, textos, bordas, sombras, raios e tipografia são atualizados
   apenas pelas CSS Custom Properties de `tokens.css`.
2. **Given** viewport de smartphone (incluindo 320px de largura), **When** a tela de login é
   exibida, **Then** o formulário ocupa a largura disponível sem rolagem horizontal e todos os
   botões e inputs têm altura mínima de 44px.
3. **Given** viewport mobile com barra de navegador dinâmica, **When** a página é exibida,
   **Then** o contêiner principal usa `min-h-dvh` e o conteúdo permanece acessível por rolagem
   vertical.
4. **Given** viewport desktop/ultrawide, **When** a tela é exibida, **Then** o layout em duas
   colunas fica centralizado com largura máxima controlada e espaçamento proporcional.
5. **Given** usuário com `prefers-reduced-motion`, **When** interage com a interface, **Then**
   animações e transições são reduzidas.

---

### User Story 3 - Cliente HTTP e entrega dockerizada (Priority: P3)

Um desenvolvedor ou operador configura a URL da API por variável de ambiente, utiliza um cliente
Axios que injeta credenciais automaticamente e executa o frontend em produção via Nginx com
fallback de SPA.

**Why this priority**: Garante integração consistente com o backend e uma entrega reproduzível
em contêiner, sem bloquear a experiência de login.

**Independent Test**: Inspecionar requisições para confirmar os headers `Authorization` e
`X-Tenant-Id`; gerar build de produção e validar o `Dockerfile`/`nginx.conf` com o trecho de
compose documentado.

**Acceptance Scenarios**:

1. **Given** `VITE_API_URL=http://localhost:8000`, **When** o cliente HTTP é criado, **Then**
   todas as chamadas usam essa base URL.
2. **Given** token e tenant presentes no `localStorage`, **When** uma requisição é enviada,
   **Then** os headers `Authorization: Bearer <token>` e `X-Tenant-Id: <tenant>` são injetados;
   quando ausentes, os headers não são enviados.
3. **Given** rota de SPA inexistente no servidor Nginx, **When** o navegador solicita a URL,
   **Then** o Nginx responde com `index.html` via `try_files $uri $uri/ /index.html`.
4. **Given** código-fonte sem erros, **When** `npm run lint` e `npm run build` são executados em
   `frontend/`, **Then** ambos terminam sem erros.

### Edge Cases

- API indisponível ou timeout: exibir mensagem amigável em pt-BR sem travar o formulário.
- Resposta de erro 401/422 da API: priorizar `message` do envelope de erro; mapear `errors` por
  campo quando presentes.
- `localStorage` indisponível ou com valor inválido: iniciar em tema claro (ou preferência do
  sistema na primeira visita) sem lançar exceção.
- JWT sem `tenant_id` ou malformado: armazenar apenas o token e não gravar tenant inválido.
- Tela muito estreita (320px) ou ultrawide (≥ 2560px): sem overflow horizontal e composição
  centralizada.
- Usuário com `must_change_password=true`: armazenar o estado retornado para orientar a próxima
  etapa do fluxo.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O projeto MUST usar React + TypeScript + Vite + Tailwind CSS v4 via
  `@tailwindcss/vite`, sem Bootstrap ou biblioteca de componentes CSS concorrente.
- **FR-002**: `frontend/src/styles/tokens.css` MUST conter tokens reais extraídos das referências
  Apple Light e Dark, separados em `:root, [data-theme="light"]` e `[data-theme="dark"]`,
  cobrindo cores, superfícies, textos, bordas, sombras, raios e tipografia.
- **FR-003**: `frontend/src/index.css` MUST importar `@import "tailwindcss";` e
  `@import "./styles/tokens.css";` e aplicar as variáveis globais no `body` com transição suave.
- **FR-004**: O tema MUST ser gerenciado por `ThemeContext`, persistido em
  `localStorage["petshop-theme"]`, respeitar `prefers-color-scheme` na primeira visita e
  sincronizar `document.documentElement.dataset.theme`.
- **FR-005**: O componente `ThemeToggle` MUST usar ícones `Sun`/`Moon` do `lucide-react`, possuir
  rótulo acessível e área de toque mínima de 44px.
- **FR-006**: A interface MUST ser mobile-first, responsiva de smartphones a telas ultrawide, sem
  rolagem horizontal indesejada, usando breakpoints Tailwind e `min-h-dvh`.
- **FR-007**: Botões, inputs e controles interativos MUST ter alvo de toque de no mínimo ~44px
  de altura.
- **FR-008**: `frontend/index.html` MUST declarar
  `<meta name="viewport" content="width=device-width, initial-scale=1.0" />` e idioma `pt-BR`.
- **FR-009**: `frontend/vite.config.ts` MUST configurar `@vitejs/plugin-react`,
  `@tailwindcss/vite` e porta `5173`.
- **FR-010**: `frontend/.env.example` e `frontend/.env` MUST definir
  `VITE_API_URL=http://localhost:8000`.
- **FR-011**: `frontend/src/api/client.ts` MUST criar instância Axios com `import.meta.env.VITE_API_URL`
  e interceptor que injeta `Authorization: Bearer <token>` e `X-Tenant-Id` a partir do
  `localStorage` quando existirem.
- **FR-012**: A tela `frontend/src/pages/Login.tsx` MUST ser fiel ao design system Apple, incluir
  `ThemeToggle` dentro do formulário, campos de e-mail e senha, validação local, estado de
  carregamento, feedback de erro/sucesso e integração com `POST /api/v1/auth/login`.
- **FR-013**: `frontend/src/App.tsx` MUST envolver a aplicação com `ThemeProvider` e renderizar
  `Login`.
- **FR-014**: `npm run lint` e `npm run build` MUST passar sem erros em `frontend/`.
- **FR-015**: `frontend/Dockerfile` MUST ser multi-stage (build com Node e runtime com Nginx) e
  `frontend/.dockerignore` MUST excluir `node_modules`, `dist`, `.env` e artefatos locais.
- **FR-016**: `frontend/nginx.conf` MUST servir a SPA com fallback
  `try_files $uri $uri/ /index.html;`, incluir endpoint de healthcheck e estar pronto para proxy
  opcional da API.
- **FR-017**: `specs/002-petshop-saas-frontend/plan.md` MUST documentar como adicionar o serviço
  `frontend` ao `docker-compose.yml` da raiz sem alterar os serviços existentes do backend.

### Key Entities

- **Tema**: preferência `'light' | 'dark'`, persistida em `localStorage` e refletida no atributo
  `data-theme` do `<html>`.
- **Sessão**: token JWT (`access_token`) e `tenant_id` extraído do payload, armazenados no
  `localStorage` para injeção automática pelo cliente HTTP.
- **Resposta de Login**: `access_token`, `token_type`, `expires_in`, `must_change_password` e
  dados do usuário (`id`, `name`, `email`, `role`, `is_active`, `must_change_password`).
- **Envelope de Erro da API**: `code`, `message` e lista opcional `errors[{ field, message }]`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% dos tokens visuais da tela de login são consumidos via CSS Custom Properties
  definidas em `tokens.css`, com variantes claras e escuras completas.
- **SC-002**: A tela de login não apresenta rolagem horizontal em viewports de 320px a 2560px.
- **SC-003**: Todos os controles interativos da tela de login atingem pelo menos 44px de altura
  ou área equivalente.
- **SC-004**: `npm run lint` e `npm run build` finalizam com código de saída 0.
- **SC-005**: O tema escolhido permanece aplicado após recarregar a página e na primeira visita
  acompanha a preferência do sistema operacional.
- **SC-006**: O build de produção é servido pelo Nginx com fallback de SPA e healthcheck
  respondendo `200`.

## Assumptions

- A API FastAPI está disponível em `http://localhost:8000` durante o desenvolvimento e expõe
  `POST /api/v1/auth/login` conforme `specs/001-petshop-saas-mvp/contracts/api.md`.
- O navegador do usuário suporta CSS Custom Properties, `dvh`, `color-mix` (usado pelo Tailwind
  v4) e `localStorage`; fallbacks seguros são aplicados quando `localStorage` falha.
- A fonte Inter é carregada via Google Fonts com fallback para fontes do sistema
  (`-apple-system`, `SF Pro`, `Helvetica Neue`).
- A URL pública da API é definida em tempo de build (`VITE_API_URL`) ou roteada por proxy reverso
  no Nginx.
- O backend e o `docker-compose.yml` existentes não são modificados nesta entrega; o serviço
  `frontend` é disponibilizado como trecho pronto para adoção.

## Fora de Escopo

- Telas autenticadas de tutores, pets, agenda, serviços, produtos, estoque, PDV e financeiro.
- Fluxo completo de troca obrigatória de senha e recuperação de senha por e-mail.
- Testes automatizados de UI e integração end-to-end nesta primeira base.
- Alterações em `specs/001-petshop-saas-mvp/` ou no backend FastAPI.
