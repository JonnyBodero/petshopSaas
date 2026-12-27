import { useEffect, useState, type ReactNode } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  BarChart3,
  CalendarDays,
  Database,
  Dna,
  FolderOpen,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Menu,
  Package,
  PawPrint,
  ReceiptText,
  Ruler,
  Scissors,
  Settings,
  ShoppingCart,
  Tags,
  Users,
  X,
} from 'lucide-react'
import type { UserRole } from '../../api/auth'
import { ThemeToggle } from '../ThemeToggle'
import { Button } from '../ui/Button'
import { useAuth } from '../../hooks/useAuth'
import { ROLE_LABELS } from '../../lib/format'

interface NavItem {
  to: string
  label: string
  icon: typeof LayoutDashboard
  roles: UserRole[]
  children?: NavItem[]
}

const ALL_ROLES: UserRole[] = ['admin', 'attendant', 'professional']
const STAFF_ROLES: UserRole[] = ['admin', 'attendant']

export const NAV_ITEMS: NavItem[] = [
  { to: '/', label: 'Visão geral', icon: LayoutDashboard, roles: ALL_ROLES },
  { to: '/agenda', label: 'Agenda', icon: CalendarDays, roles: ALL_ROLES },
  { to: '/tutores', label: 'Tutores e pets', icon: PawPrint, roles: STAFF_ROLES },
  { to: '/servicos', label: 'Serviços', icon: Scissors, roles: STAFF_ROLES },
  { to: '/produtos', label: 'Produtos e estoque', icon: Package, roles: STAFF_ROLES },
  { to: '/pdv', label: 'PDV', icon: ShoppingCart, roles: STAFF_ROLES },
  { to: '/financeiro', label: 'Financeiro', icon: BarChart3, roles: ['admin'] },
  {
    to: '/tabelas-auxiliares',
    label: 'Tabelas auxiliares',
    icon: Database,
    roles: STAFF_ROLES,
    children: [
      {
        to: '/tabelas-auxiliares/produtos/nomes',
        label: 'Nomes de produto',
        icon: Package,
        roles: STAFF_ROLES,
      },
      {
        to: '/tabelas-auxiliares/produtos/categorias',
        label: 'Categorias de produto',
        icon: Tags,
        roles: STAFF_ROLES,
      },
      {
        to: '/tabelas-auxiliares/produtos/unidades',
        label: 'Unidades de produto',
        icon: Ruler,
        roles: STAFF_ROLES,
      },
      {
        to: '/tabelas-auxiliares/pets/especies',
        label: 'Espécies de pet',
        icon: PawPrint,
        roles: STAFF_ROLES,
      },
      {
        to: '/tabelas-auxiliares/pets/racas',
        label: 'Raças de pet',
        icon: Dna,
        roles: STAFF_ROLES,
      },
      {
        to: '/tabelas-auxiliares/financeiro/descricoes',
        label: 'Descrições de despesa',
        icon: ReceiptText,
        roles: ['admin'],
      },
      {
        to: '/tabelas-auxiliares/financeiro/categorias',
        label: 'Categorias de despesa',
        icon: FolderOpen,
        roles: ['admin'],
      },
    ],
  },
  { to: '/usuarios', label: 'Usuários', icon: Users, roles: ['admin'] },
  { to: '/configuracoes', label: 'Configurações', icon: Settings, roles: ['admin'] },
]

function Brand() {
  return (
    <div className="flex items-center gap-3">
      <span className="inline-flex size-10 shrink-0 items-center justify-center rounded-[var(--radius-control)] bg-inverse text-on-inverse">
        <PawPrint aria-hidden="true" className="size-5" strokeWidth={2} />
      </span>
      <span className="min-w-0">
        <span className="block truncate text-body-strong font-semibold text-ink">
          Petshop SaaS
        </span>
        <span className="block truncate text-micro text-ink-tertiary">
          Gestão para petshops
        </span>
      </span>
    </div>
  )
}

function SidebarContent({
  items,
  onNavigate,
}: {
  items: NavItem[]
  onNavigate?: () => void
}) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  if (!user) {
    return null
  }

  const initials = user.name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('')

  function handleLogout() {
    logout()
    onNavigate?.()
    navigate('/login', { replace: true })
  }

  return (
    <>
      <div className="px-5 py-5">
        <Brand />
      </div>

      <nav aria-label="Navegação principal" className="flex-1 space-y-1 overflow-y-auto px-3 pb-4">
        {items.map((item) => {
          const Icon = item.icon
          const children = item.children ?? []
          return (
            <div key={item.to}>
              <NavLink
                to={item.to}
                end={item.to === '/'}
                onClick={onNavigate}
                className={({ isActive }) =>
                  [
                    'flex min-h-11 items-center gap-3 rounded-[var(--radius-control)] px-3 py-2.5 text-caption font-semibold transition-colors duration-[var(--duration-fast)]',
                    isActive
                      ? 'bg-pressed text-ink'
                      : 'text-ink-secondary hover:bg-pressed/60 hover:text-ink',
                  ].join(' ')
                }
              >
                {({ isActive }) => (
                  <>
                    <Icon
                      aria-hidden="true"
                      className={`size-[18px] shrink-0 ${isActive ? 'text-accent' : ''}`}
                      strokeWidth={1.85}
                    />
                    <span className="truncate">{item.label}</span>
                  </>
                )}
              </NavLink>
              {children.length > 0 ? (
                <div className="ml-4 mt-1 space-y-1 border-l border-line pl-2">
                  {children.map((child) => {
                    const ChildIcon = child.icon
                    return (
                      <NavLink
                        key={child.to}
                        to={child.to}
                        onClick={onNavigate}
                        className={({ isActive }) =>
                          [
                            'flex min-h-11 items-center gap-2 rounded-[var(--radius-control)] px-2.5 py-2 text-micro font-semibold transition-colors duration-[var(--duration-fast)]',
                            isActive
                              ? 'bg-pressed text-ink'
                              : 'text-ink-secondary hover:bg-pressed/60 hover:text-ink',
                          ].join(' ')
                        }
                      >
                        {({ isActive }) => (
                          <>
                            <ChildIcon
                              aria-hidden="true"
                              className={`size-4 shrink-0 ${isActive ? 'text-accent' : ''}`}
                              strokeWidth={1.85}
                            />
                            <span className="truncate">{child.label}</span>
                          </>
                        )}
                      </NavLink>
                    )
                  })}
                </div>
              ) : null}
            </div>
          )
        })}
      </nav>

      <div className="border-t border-line p-3">
        <NavLink
          to="/alterar-senha"
          onClick={onNavigate}
          className={({ isActive }) =>
            [
              'flex min-h-11 items-center gap-3 rounded-[var(--radius-control)] px-3 py-2.5 text-caption font-semibold transition-colors duration-[var(--duration-fast)]',
              isActive
                ? 'bg-pressed text-ink'
                : 'text-ink-secondary hover:bg-pressed/60 hover:text-ink',
            ].join(' ')
          }
        >
          <KeyRound aria-hidden="true" className="size-[18px] shrink-0" strokeWidth={1.85} />
          Alterar senha
        </NavLink>

        <div className="mt-2 flex items-center gap-3 rounded-[var(--radius-control)] bg-elevated px-3 py-2.5">
          <span
            aria-hidden="true"
            className="inline-flex size-9 shrink-0 items-center justify-center rounded-full bg-accent/15 text-micro font-bold text-accent"
          >
            {initials || '?'}
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-caption font-semibold text-ink">{user.name}</p>
            <p className="truncate text-micro text-ink-tertiary">
              {ROLE_LABELS[user.role]} · {user.email}
            </p>
          </div>
        </div>

        <Button variant="ghost" onClick={handleLogout} className="mt-1 w-full justify-start px-3">
          <LogOut aria-hidden="true" className="size-4" />
          Sair da conta
        </Button>
      </div>
    </>
  )
}

export function AppLayout() {
  const { user, logout } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const [mobileOpen, setMobileOpen] = useState(false)

  useEffect(() => {
    setMobileOpen(false)
  }, [location.pathname])

  if (!user) {
    return null
  }

  const items = NAV_ITEMS.filter((item) => item.roles.includes(user.role)).map((item) => ({
    ...item,
    children: item.children?.filter((child) => child.roles.includes(user.role)),
  }))
  const allItems = items.flatMap((item) => [item, ...(item.children ?? [])])
  const current =
    [...allItems]
      .sort((a, b) => b.to.length - a.to.length)
      .find((item) => (item.to === '/' ? location.pathname === '/' : location.pathname.startsWith(item.to))) ?? null

  function handleLogout() {
    logout()
    navigate('/login', { replace: true })
  }

  const initials = user.name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('')

  return (
    <div className="min-h-dvh bg-page">
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 flex-col border-r border-line bg-card lg:flex">
        <SidebarContent items={items} />
      </aside>

      {mobileOpen ? (
        <div className="fixed inset-0 z-50 lg:hidden" role="presentation">
          <button
            type="button"
            aria-label="Fechar menu"
            onClick={() => setMobileOpen(false)}
            className="absolute inset-0 bg-black/45 backdrop-blur-sm"
          />
          <aside className="relative flex h-full w-[min(20rem,86vw)] flex-col border-r border-line bg-card shadow-2xl">
            <div className="absolute right-3 top-5 z-10">
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                aria-label="Fechar menu"
                className="inline-flex size-11 items-center justify-center rounded-full text-ink-secondary hover:bg-pressed hover:text-ink"
              >
                <X aria-hidden="true" className="size-5" />
              </button>
            </div>
            <SidebarContent items={items} onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      ) : null}

      <div className="lg:pl-64">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-line bg-card/85 px-4 backdrop-blur-md sm:px-6 lg:px-8">
          <div className="flex min-w-0 items-center gap-2.5">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Abrir menu"
              className="inline-flex size-11 items-center justify-center rounded-[var(--radius-control)] text-ink hover:bg-pressed focus-visible:outline-none focus-visible:shadow-[var(--shadow-focus-ring)] lg:hidden"
            >
              <Menu aria-hidden="true" className="size-5" />
            </button>
            <span className="truncate text-caption font-semibold text-ink lg:hidden">
              Petshop SaaS
            </span>
            <span className="hidden text-caption font-semibold text-ink-secondary lg:block">
              {current?.label ?? 'Petshop SaaS'}
            </span>
          </div>

          <div className="flex items-center gap-1.5 sm:gap-3">
            <ThemeToggle />
            <div className="hidden items-center gap-2.5 rounded-[var(--radius-pill)] border border-line bg-elevated px-2.5 py-1.5 sm:flex">
              <span
                aria-hidden="true"
                className="inline-flex size-7 items-center justify-center rounded-full bg-accent/15 text-nano font-bold text-accent"
              >
                {initials || '?'}
              </span>
              <span className="max-w-36 truncate text-micro font-semibold text-ink">
                {user.name}
              </span>
            </div>
            <Button
              variant="ghost"
              onClick={handleLogout}
              aria-label="Sair da conta"
              className="px-3"
            >
              <LogOut aria-hidden="true" className="size-4" />
              <span className="hidden sm:inline">Sair</span>
            </Button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

export function AccessDenied({ message }: { message?: ReactNode }) {
  return (
    <div className="mx-auto max-w-lg rounded-[var(--radius-feature)] border border-line bg-card p-6 text-center shadow-[var(--shadow-card)]">
      <h1 className="font-heading text-title font-semibold text-ink">Acesso restrito</h1>
      <p className="mt-2 text-caption text-ink-secondary">
        {message ?? 'Seu perfil não tem permissão para acessar esta área.'}
      </p>
    </div>
  )
}
