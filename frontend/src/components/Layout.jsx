import { LayoutDashboard, LogOut, Ticket, TicketCheck, CalendarDays } from 'lucide-react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'

import { useAuth } from '../context/AuthContext'
import { Button, ButtonLink } from './ui'

function NavItem({ to, icon: Icon, children }) {
  return (
    <NavLink
      to={to}
      end={to === '/'}
      className={({ isActive }) =>
        `flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition ${
          isActive ? 'bg-indigo-50 text-indigo-700' : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
        }`
      }
    >
      <Icon className="size-4" />
      <span className="hidden sm:inline">{children}</span>
    </NavLink>
  )
}

export function Layout() {
  const { currentUser, isCheckingSession, logout } = useAuth()
  const navigate = useNavigate()
  const isCustomer = currentUser?.role === 'CUSTOMER'
  const canManageEvents = currentUser?.role === 'ORGANIZER' || currentUser?.role === 'ADMIN'

  function handleLogout() {
    logout()
    navigate('/', { replace: true })
  }

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-40 border-b border-slate-200/70 bg-white/80 backdrop-blur-lg">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5">
            <span className="flex size-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-fuchsia-500 text-white shadow-lg shadow-indigo-500/30">
              <Ticket className="size-5" />
            </span>
            <span className="text-lg font-bold tracking-tight">TicketHub</span>
          </Link>

          <nav className="flex items-center gap-1">
            <NavItem to="/" icon={CalendarDays}>
              Events
            </NavItem>
            {isCustomer && (
              <NavItem to="/bookings" icon={TicketCheck}>
                My Bookings
              </NavItem>
            )}
            {canManageEvents && (
              <NavItem to="/organizer" icon={LayoutDashboard}>
                Dashboard
              </NavItem>
            )}
          </nav>

          <div className="flex items-center gap-2">
            {/* Render nothing until the saved session is checked, so logged-in users don't see "Log in" flash. */}
            {isCheckingSession ? null : currentUser ? (
              <>
                <div className="hidden text-right md:block">
                  <p className="text-sm leading-tight font-semibold text-slate-900">{currentUser.full_name}</p>
                  <p className="text-xs leading-tight text-slate-500 capitalize">{currentUser.role.toLowerCase()}</p>
                </div>
                <Button variant="ghost" size="sm" onClick={handleLogout} title="Log out" aria-label="Log out">
                  <LogOut className="size-4" />
                </Button>
              </>
            ) : (
              <>
                <ButtonLink to="/login" variant="ghost" size="sm">
                  Log in
                </ButtonLink>
                <ButtonLink to="/register" size="sm">
                  Sign up
                </ButtonLink>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 sm:py-10">
        <Outlet />
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-2 px-4 py-6 text-xs text-slate-500 sm:flex-row sm:px-6">
          <p>© 2026 TicketHub · Fair tickets, no overbooking.</p>
          <p>Payments are simulated for this demo.</p>
        </div>
      </footer>
    </div>
  )
}
