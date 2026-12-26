# 🐾 Petshop SaaS — API Backend (MVP)

API REST multi-tenant para gestão completa de petshops, construída com **Python 3.12**, **FastAPI**, **SQLAlchemy**, **PostgreSQL** e **Alembic**, totalmente containerizada com **Docker**.

![Versão](https://img.shields.io/badge/version-v1.0.0--mvp-blue)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Docker-4169E1?logo=postgresql&logoColor=white)
![Testes](https://img.shields.io/badge/tests-163%20passed-brightgreen)

---

## ✨ Funcionalidades do MVP

- **Autenticação & Multi-tenancy (US1):** Onboarding de clínicas/petshops, login JWT, controle de acesso baseado em papéis (RBAC), troca obrigatória de senha, proteção do último Admin e isolamento estrito entre tenants.
- **Tutores & Pets (US2):** Cadastro, busca e histórico completo de tutores e animais vinculados ao tenant.
- **Serviços & Agenda (US3):** Catálogo de serviços, agendamento com detecção de conflitos e concorrência, transições de status e visão restrita para perfil Profissional.
- **Produtos, Estoque & PDV (US4):** Controle de produtos e estoque, ponto de venda (PDV) com preços vigentes, snapshots, operações atômicas, inativação e cancelamento integral com estorno.
- **Financeiro (US5):** Registro imutável de despesas manuais (somente Admin), listagem paginada por período/tipo e resumo financeiro (receitas líquidas de estornos, despesas e saldo).
- **Padronização & Qualidade:** Mensagens de validação em pt-BR, documentação interativa OpenAPI (`/docs`), migrações versionadas com Alembic e cobertura de testes automatizados (unitários, integração e segurança/isolamento de tenants).

---

## 🛠️ Stack Tecnológica

- **Linguagem / Runtime:** Python 3.12 + `uv` (gerenciamento de dependências)
- **Framework Web:** FastAPI
- **ORM & Migrações:** SQLAlchemy + Alembic
- **Banco de Dados:** PostgreSQL
- **Infraestrutura:** Docker Engine & Docker Compose
- **Qualidade de Código:** Pytest, Ruff (lint/format) e Mypy

---

## 🚀 Como Executar com Docker


### 1. Clonar o repositório
```bash
git clone https://github.com/JonnyBodero/petshopSaas.git
cd petshopSaas
```

