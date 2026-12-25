<!--
Sync Impact Report
Version change: 1.0.0 -> 2.0.0
Bump rationale: MAJOR because principles were removed and redefined
(obligatory test-first and observability were eliminated, and new stack and coding-standard
constraints were introduced).
Modified principles:
- I. Multi-Tenant Data Isolation -> I. Arquitetura e Multi-tenancy
- III. Test-First Delivery (NON-NEGOTIABLE) -> IV. Testes e Confiabilidade
- V. Observability and Operational Simplicity -> V. Simplicidade e Evolução
Added principles:
- II. Stack Técnica
- III. Padrões de Código e Qualidade
Removed principles:
- II. Domain-First Modularity
- IV. Contract and Integration Testing
- Observability requirements from former principle V
Modified sections:
- Additional Constraints -> Restrições Adicionais
- Development Workflow -> Fluxo de Desenvolvimento e Qualidade
- Governance -> Governança
Added sections: none
Removed sections: none
Follow-up TODOs: none
-->

# Constituição do petshopSaas

## Princípios Fundamentais

### I. Arquitetura e Multi-tenancy

O petshopSaas é um SaaS multi-tenant para gestão de petshops, cobrindo agenda de banho e tosa,
cadastro e prontuário de pets, tutores, estoque, PDV e financeiro básico. Toda entidade e
operação de negócio DEVE ser isolada por tenant (`tenant_id`), e todas as consultas, rotas e
testes DEVEM aplicar esse isolamento; qualquer acesso cruzado entre estabelecimentos é
proibido. A arquitetura DEVE seguir camadas simples e testáveis: API -> Services/Use Cases ->
Repositories/Models. Razão: o isolamento entre estabelecimentos é requisito de segurança e
confiança, e camadas explícitas mantêm o sistema testável.

### II. Stack Técnica

O backend DEVE usar Python 3.12+ com FastAPI, Pydantic v2 e SQLAlchemy 2.0, adotando de forma
consistente o modo async ou sync em todo o projeto. O banco de dados DEVE ser PostgreSQL 15+,
com todas as mudanças de schema versionadas via Alembic. O ambiente local DEVE rodar API e
banco com Docker e Docker Compose de forma reproduzível. Dependências DEVEM ser gerenciadas
com uv ou Poetry. Razão: uma stack única e reproduzível reduz divergências entre ambientes e
facilita a manutenção.

### III. Padrões de Código e Qualidade

Todas as funções, schemas e retornos DEVEM ter tipagem estática. Identificadores de código,
tabelas, colunas e variáveis DEVEM estar em inglês; mensagens de erro para usuários e
documentação DEVEM estar em português (pt-BR). As rotas da API NÃO PODEM conter lógica de
negócio; ela DEVE ficar em services ou use cases. Configurações e segredos DEVEM vir
exclusivamente de variáveis de ambiente, e arquivos `.env` NÃO PODEM ser versionados. Razão:
tipagem e separação de responsabilidades reduzem defeitos, e segredos fora do repositório
evitam vazamentos.

### IV. Testes e Confiabilidade

Testes automatizados com `pytest` DEVEM cobrir os fluxos críticos de negócio e o isolamento
entre tenants. Toda nova funcionalidade DEVE incluir validação de entrada, tratamento explícito
de erros HTTP e testes básicos antes de ser considerada concluída. Razão: isolamento e erros
previsíveis são requisitos de operação segura de um SaaS.

### V. Simplicidade e Evolução

Abstrações prematuras e dependências desnecessárias NÃO DEVEM ser adicionadas. Soluções
explícitas, fáceis de auditar e de manter DEVEM ser preferidas, mantendo um monorepo simples
caso haja frontend no futuro. Razão: simplicidade reduz custo de manutenção e risco
operacional.

## Restrições Adicionais

- PostgreSQL é o único banco de dados de produção, e toda mudança de schema DEVE ocorrer por
  migration Alembic.
- Todas as rotas autenticadas DEVEM derivar o tenant do contexto autenticado no servidor,
  nunca apenas de entrada do cliente.
- Credenciais, tokens e segredos NÃO PODEM ser versionados; arquivos `.env` permanecem fora do
  controle de versão.
- Dependências DEVEM ser declaradas no gerenciador escolhido (uv ou Poetry) para builds
  reproduzíveis.
- Documentação e mensagens voltadas ao usuário DEVEM ser escritas em pt-BR.

## Fluxo de Desenvolvimento e Qualidade

- Novas funcionalidades DEVEM ser especificadas, planejadas e detalhadas em tarefas antes da
  implementação; requisitos ambíguos DEVEM ser resolvidos antes de codificar.
- Antes de concluir uma entrega, o autor DEVE garantir tipagem, validação de entrada,
  tratamento explícito de erros HTTP e testes com `pytest` cobrindo fluxos críticos e
  isolamento por tenant.
- Revisões DEVEM verificar aderência a esta constituição: camadas, ausência de lógica de
  negócio em rotas, idioma de identificadores e mensagens, uso de variáveis de ambiente para
  segredos e isolamento por tenant.
- Mudanças de schema DEVEM ser feitas por migrations Alembic versionadas no repositório.
- Comportamento alterado DEVE atualizar a documentação em pt-BR na mesma entrega.

## Governança

Esta constituição prevalece sobre práticas locais conflitantes. Toda entrega e revisão DEVE
verificar conformidade; qualquer desvio ou complexidade adicional DEVE ser justificado por
escrito e aprovado por um mantenedor.

Emendas DEVEM ser propostas por escrito com justificativa, princípios afetados e impacto de
migração, e aprovadas pelos mantenedores antes de entrar em vigor. Emendas seguem
versionamento semântico: MAJOR para remoção ou redefinição incompatível de princípios, MINOR
para novos princípios ou orientação materialmente ampliada, PATCH para esclarecimentos e
correções de redação. Toda emenda DEVE registrar versão, data de ratificação e data da última
alteração. A conformidade DEVE ser revisada pelo menos uma vez por release; violações DEVEM ser
documentadas com responsável e prazo de correção.

**Version**: 2.0.0 | **Ratified**: 2026-12-25 | **Last Amended**: 2026-12-25
