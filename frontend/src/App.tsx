import type { ReactNode } from 'react'
import {
  BrowserRouter,
  Navigate,
  Outlet,
  Route,
  Routes,
  useLocation,
} from 'react-router-dom'
import { LoaderCircle, PawPrint } from 'lucide-react'
import type { UserRole } from './api/auth'
import { AppLayout, AccessDenied } from './components/layout/AppLayout'
import { AuthProvider } from './contexts/AuthContext'
import { ThemeProvider } from './contexts/ThemeContext'
import { useAuth } from './hooks/useAuth'
import { Appointments } from './pages/Appointments'
import { AuxiliaryReferencePage, AuxiliaryTables } from './pages/AuxiliaryTables'
import { ChangePassword } from './pages/ChangePassword'
import { Dashboard } from './pages/Dashboard'
import { Financial } from './pages/Financial'
import { Login } from './pages/Login'
import { Products } from './pages/Products'
import { Sales } from './pages/Sales'
import { Services } from './pages/Services'
import { Settings } from './pages/Settings'
import { Tutors } from './pages/Tutors'
import { Users } from './pages/Users'

const STAFF_ROLES: UserRole[] = ['admin', 'attendant']
const ADMIN_ROLES: UserRole[] = ['admin']

function FullScreenLoader({ label }: { label: string }) {
  return (
    <div className="flex min-h-dvh items-center justify-center bg-page px-4 text-ink">
      <div className="flex flex-col items-center gap-3 text-center">
        <span className="inline-flex size-12 items-center justify-center rounded-[var(--radius-control)] bg-inverse text-on-inverse">
          <PawPrint aria-hidden="true" className="size-6" strokeWidth={2} />
        </span>
        <p className="inline-flex items-center gap-2 text-caption text-ink-secondary">
          <LoaderCircle aria-hidden="true" className="size-4 animate-spin text-accent" />
          {label}
        </p>
      </div>
    </div>
  )
}

function getSafeFrom(state: unknown): string | null {
  if (typeof state !== 'object' || state === null || !('from' in state)) {
    return null
  }
  const from = (state as { from?: unknown }).from
  if (
    typeof from !== 'string' ||
    !from.startsWith('/') ||
    from.startsWith('//') ||
    from === '/login'
  ) {
    return null
  }
  return from
}

function PublicOnlyRoute() {
  const { user, isBootstrapping, mustChangePassword } = useAuth()
  const location = useLocation()

  if (isBootstrapping) {
    return <FullScreenLoader label="Verificando sua sessão..." />
  }

  if (user) {
    const from = getSafeFrom(location.state)
    const destination = mustChangePassword ? '/alterar-senha' : (from ?? '/')
    return <Navigate to={destination} replace />
  }

  return <Outlet />
}

function RequireAuth() {
  const { user, isBootstrapping, mustChangePassword, loggedOutExplicitly } = useAuth()
  const location = useLocation()

  if (isBootstrapping) {
    return <FullScreenLoader label="Verificando sua sessão..." />
  }

  if (!user) {
    return (
      <Navigate
        to="/login"
        replace
        state={
          loggedOutExplicitly
            ? undefined
            : { from: `${location.pathname}${location.search}` }
        }
      />
    )
  }

  if (mustChangePassword && location.pathname !== '/alterar-senha') {
    return <Navigate to="/alterar-senha" replace />
  }

  return <Outlet />
}

function RequireRole({ roles, children }: { roles: UserRole[]; children: ReactNode }) {
  const { user } = useAuth()

  if (!user) {
    return null
  }

  if (!roles.includes(user.role)) {
    return <AccessDenied />
  }

  return <>{children}</>
}

function AppRoutes() {
  return (
    <Routes>
      <Route element={<PublicOnlyRoute />}>
        <Route path="/login" element={<Login />} />
      </Route>

      <Route element={<RequireAuth />}>
        <Route path="/alterar-senha" element={<ChangePassword />} />
        <Route element={<AppLayout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/agenda" element={<Appointments />} />
          <Route
            path="/tutores"
            element={
              <RequireRole roles={STAFF_ROLES}>
                <Tutors />
              </RequireRole>
            }
          />
          <Route
            path="/servicos"
            element={
              <RequireRole roles={STAFF_ROLES}>
                <Services />
              </RequireRole>
            }
          />
          <Route
            path="/produtos"
            element={
              <RequireRole roles={STAFF_ROLES}>
                <Products />
              </RequireRole>
            }
          />
          <Route
            path="/pdv"
            element={
              <RequireRole roles={STAFF_ROLES}>
                <Sales />
              </RequireRole>
            }
          />
          <Route
            path="/financeiro"
            element={
              <RequireRole roles={ADMIN_ROLES}>
                <Financial />
              </RequireRole>
            }
          />
          <Route
            path="/tabelas-auxiliares"
            element={
              <RequireRole roles={STAFF_ROLES}>
                <AuxiliaryTables />
              </RequireRole>
            }
          />
          <Route
            path="/tabelas-auxiliares/:section/:key"
            element={
              <RequireRole roles={STAFF_ROLES}>
                <AuxiliaryReferencePage />
              </RequireRole>
            }
          />
          <Route
            path="/usuarios"
            element={
              <RequireRole roles={ADMIN_ROLES}>
                <Users />
              </RequireRole>
            }
          />
          <Route
            path="/configuracoes"
            element={
              <RequireRole roles={ADMIN_ROLES}>
                <Settings />
              </RequireRole>
            }
          />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

function App() {
  return (
    <ThemeProvider>
      <BrowserRouter>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </BrowserRouter>
    </ThemeProvider>
  )
}

export default App
