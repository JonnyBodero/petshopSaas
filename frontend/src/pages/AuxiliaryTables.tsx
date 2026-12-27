import { Link, Navigate, useParams } from 'react-router-dom'
import { ChevronRight } from 'lucide-react'
import type { UserRole } from '../api/auth'
import type { AuxiliaryApiKey } from '../api/references'
import { AccessDenied } from '../components/layout/AppLayout'
import { ReferenceManager } from '../components/references/ReferenceManager'
import { PageHeader } from '../components/ui/PageHeader'
import { useAuth } from '../hooks/useAuth'

interface AuxiliaryConfig {
  section: 'produtos' | 'pets' | 'financeiro'
  sectionLabel: string
  key: string
  to: string
  title: string
  description: string
  label: string
  placeholder: string
  apiKey: AuxiliaryApiKey
  roles: UserRole[]
  manageRoles: UserRole[]
  speciesMode?: boolean
}

export const AUXILIARY_CONFIGS: AuxiliaryConfig[] = [
  {
    section: 'produtos',
    sectionLabel: 'Produtos',
    key: 'nomes',
    to: '/tabelas-auxiliares/produtos/nomes',
    title: 'Nomes de produto',
    description: 'Catálogo de nomes disponíveis para cadastro de produtos.',
    label: 'Nome do produto',
    placeholder: 'Ex.: Ração Premium 10kg',
    apiKey: 'productNames',
    roles: ['admin', 'attendant'],
    manageRoles: ['admin'],
  },
  {
    section: 'produtos',
    sectionLabel: 'Produtos',
    key: 'categorias',
    to: '/tabelas-auxiliares/produtos/categorias',
    title: 'Categorias de produto',
    description: 'Categorias usadas para organizar o catálogo de produtos.',
    label: 'Nome da categoria',
    placeholder: 'Ex.: Rações',
    apiKey: 'productCategories',
    roles: ['admin', 'attendant'],
    manageRoles: ['admin'],
  },
  {
    section: 'produtos',
    sectionLabel: 'Produtos',
    key: 'unidades',
    to: '/tabelas-auxiliares/produtos/unidades',
    title: 'Unidades de produto',
    description: 'Unidades de medida e embalagem usadas nos produtos e no estoque.',
    label: 'Nome da unidade',
    placeholder: 'Ex.: kg',
    apiKey: 'productUnits',
    roles: ['admin', 'attendant'],
    manageRoles: ['admin'],
  },
  {
    section: 'pets',
    sectionLabel: 'Pets',
    key: 'especies',
    to: '/tabelas-auxiliares/pets/especies',
    title: 'Espécies de pet',
    description: 'Espécies disponíveis para o cadastro de pets.',
    label: 'Nome da espécie',
    placeholder: 'Ex.: cachorro',
    apiKey: 'petSpecies',
    roles: ['admin', 'attendant'],
    manageRoles: ['admin', 'attendant'],
  },
  {
    section: 'pets',
    sectionLabel: 'Pets',
    key: 'racas',
    to: '/tabelas-auxiliares/pets/racas',
    title: 'Raças de pet',
    description: 'Raças vinculadas a cada espécie de pet.',
    label: 'Nome da raça',
    placeholder: 'Ex.: SRD',
    apiKey: 'petBreeds',
    roles: ['admin', 'attendant'],
    manageRoles: ['admin', 'attendant'],
    speciesMode: true,
  },
  {
    section: 'financeiro',
    sectionLabel: 'Financeiro',
    key: 'descricoes',
    to: '/tabelas-auxiliares/financeiro/descricoes',
    title: 'Descrições de despesa',
    description: 'Descrições padronizadas usadas no lançamento de despesas.',
    label: 'Nome da descrição',
    placeholder: 'Ex.: Energia elétrica',
    apiKey: 'expenseDescriptions',
    roles: ['admin'],
    manageRoles: ['admin'],
  },
  {
    section: 'financeiro',
    sectionLabel: 'Financeiro',
    key: 'categorias',
    to: '/tabelas-auxiliares/financeiro/categorias',
    title: 'Categorias de despesa',
    description: 'Categorias padronizadas usadas no lançamento de despesas.',
    label: 'Nome da categoria de despesa',
    placeholder: 'Ex.: Utilidades',
    apiKey: 'expenseCategories',
    roles: ['admin'],
    manageRoles: ['admin'],
  },
]

export function AuxiliaryTables() {
  const { user } = useAuth()
  if (!user) return null

  const visible = AUXILIARY_CONFIGS.filter((config) => config.roles.includes(user.role))
  const sections = ['produtos', 'pets', 'financeiro'] as const

  return (
    <div>
      <PageHeader
        title="Tabelas auxiliares"
        description="Gerencie os catálogos usados nos formulários de produtos, pets e financeiro."
      />
      <div className="space-y-6">
        {sections.map((section) => {
          const configs = visible.filter((config) => config.section === section)
          if (configs.length === 0) return null
          return (
            <section key={section}>
              <h2 className="font-heading text-[1.375rem] font-semibold text-ink">
                {configs[0].sectionLabel}
              </h2>
              <div className="mt-3 grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                {configs.map((config) => (
                  <Link
                    key={config.to}
                    to={config.to}
                    className="group flex min-h-24 items-center justify-between gap-3 rounded-[var(--radius-feature)] border border-line bg-card p-4 shadow-[var(--shadow-card)] transition-colors hover:border-accent/40 hover:bg-pressed"
                  >
                    <span className="min-w-0">
                      <span className="block text-body-strong font-semibold text-ink">
                        {config.title}
                      </span>
                      <span className="mt-1 block text-micro text-ink-secondary">
                        {config.description}
                      </span>
                    </span>
                    <ChevronRight
                      aria-hidden="true"
                      className="size-4 shrink-0 text-ink-tertiary group-hover:text-accent"
                    />
                  </Link>
                ))}
              </div>
            </section>
          )
        })}
      </div>
    </div>
  )
}

export function AuxiliaryReferencePage() {
  const { user } = useAuth()
  const { section, key } = useParams()
  const config = AUXILIARY_CONFIGS.find(
    (item) => item.section === section && item.key === key,
  )
  if (!config) {
    return <Navigate to="/tabelas-auxiliares" replace />
  }
  if (!user) return null
  if (!config.roles.includes(user.role)) {
    return <AccessDenied />
  }
  const canManage = config.manageRoles.includes(user.role)
  return (
    <ReferenceManager
      title={config.title}
      description={config.description}
      label={config.label}
      placeholder={config.placeholder}
      apiKey={config.apiKey}
      canManage={canManage}
      speciesMode={config.speciesMode}
    />
  )
}
