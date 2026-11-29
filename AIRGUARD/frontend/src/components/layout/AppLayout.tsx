import { Outlet, NavLink, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard, Map, Bell, BarChart2, Heart, Settings,
  LogOut, Leaf, Menu, X, Wifi, WifiOff, ChevronDown,
} from 'lucide-react'
import { useState, useEffect } from 'react'
import { useAuth } from '../../app/AuthContext'
import toast from 'react-hot-toast'
import clsx from 'clsx'

const NAV_ITEMS = [
  { to: '/dashboard', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/map', icon: Map, label: 'Air Quality Map' },
  { to: '/alerts', icon: Bell, label: 'Alerts' },
  { to: '/analytics', icon: BarChart2, label: 'Analytics' },
  { to: '/health', icon: Heart, label: 'Health Advisor' },
  { to: '/settings', icon: Settings, label: 'Settings' },
]

const BOTTOM_NAV_ITEMS = [
  { to: '/dashboard', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/map', icon: Map, label: 'Map' },
  { to: '/alerts', icon: Bell, label: 'Alerts' },
  { to: '/analytics', icon: BarChart2, label: 'Analytics' },
  { to: '/health', icon: Heart, label: 'Health' },
  { to: '/settings', icon: Settings, label: 'Settings' },
]

export default function AppLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [isOnline, setIsOnline] = useState(navigator.onLine)

  useEffect(() => {
    const handleOnline = () => setIsOnline(true)
    const handleOffline = () => setIsOnline(false)
    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)
    return () => {
      window.removeEventListener('online', handleOnline)
      window.removeEventListener('offline', handleOffline)
    }
  }, [])

  const handleLogout = async () => {
    await logout()
    toast.success('Logged out successfully')
    navigate('/auth/login')
  }

  const initials = user?.full_name
    ?.split(' ')
    .map(n => n[0])
    .join('')
    .slice(0, 2)
    .toUpperCase() || '?'

  return (
    <div className="flex h-screen bg-navy-950 overflow-hidden">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/60 backdrop-blur-xs z-40 md:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Sidebar (drawer on mobile, persistent on tablet/desktop) */}
      <aside
        className={clsx(
          'fixed md:relative inset-y-0 left-0 z-50 md:z-30 w-72 max-w-[85vw] md:w-56 lg:w-64 flex flex-col',
          'bg-navy-900 border-r border-white/[0.06] transition-transform duration-300 ease-in-out',
          sidebarOpen ? 'translate-x-0' : '-translate-x-full md:translate-x-0'
        )}
        aria-label="Sidebar navigation"
      >
        {/* Logo */}
        <div className="p-4 sm:p-6 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 bg-brand-500 rounded-lg flex items-center justify-center shadow-lg shadow-brand-500/20">
              <Leaf className="w-4 h-4 text-white" strokeWidth={2.5} />
            </div>
            <span className="text-lg font-bold text-white tracking-tight">AirGuard</span>
          </div>
          <button
            onClick={() => setSidebarOpen(false)}
            className="md:hidden text-slate-400 hover:text-white p-1.5 rounded-lg hover:bg-white/5"
            aria-label="Close sidebar"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Online status */}
        <div className="px-4 pb-2">
          <div className={clsx(
            'flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium w-fit',
            isOnline
              ? 'bg-brand-500/10 text-brand-400'
              : 'bg-red-500/10 text-red-400'
          )}>
            {isOnline ? <Wifi className="w-3 h-3" /> : <WifiOff className="w-3 h-3" />}
            {isOnline ? 'Online' : 'Offline — Cached data'}
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex-1 px-3 py-2 space-y-1 overflow-y-auto" aria-label="Main navigation">
          {NAV_ITEMS.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                clsx('nav-link text-sm py-2.5 px-3.5', isActive && 'nav-link-active')
              }
              aria-current={undefined}
            >
              {({ isActive }) => (
                <>
                  <Icon
                    className={clsx('w-5 h-5 flex-shrink-0', isActive ? 'text-brand-400' : 'text-slate-400')}
                    aria-hidden="true"
                  />
                  <span className="truncate">{label}</span>
                </>
              )}
            </NavLink>
          ))}
        </nav>

        {/* User profile & logout */}
        <div className="p-4 border-t border-white/[0.06] bg-navy-950/40">
          <div className="flex items-center gap-3 mb-3">
            <div className="w-9 h-9 rounded-full bg-brand-500/20 border border-brand-500/40 flex items-center justify-center text-brand-400 font-bold text-sm flex-shrink-0">
              {initials}
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-slate-100 truncate">
                {user?.full_name}
              </p>
              <p className="text-xs text-slate-500 truncate">{user?.email}</p>
            </div>
          </div>
          <button
            onClick={handleLogout}
            className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-slate-400 hover:text-red-400 hover:bg-red-500/10 transition-colors text-sm"
          >
            <LogOut className="w-4 h-4 flex-shrink-0" aria-hidden="true" />
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      {/* Main content */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* Top bar (mobile) */}
        <header className="md:hidden flex items-center justify-between px-3 sm:px-4 py-2.5 bg-navy-900 border-b border-white/[0.06] sticky top-0 z-20">
          <button
            onClick={() => setSidebarOpen(true)}
            className="text-slate-400 hover:text-white p-1.5 rounded-lg hover:bg-white/5 transition-colors"
            aria-label="Open menu"
          >
            <Menu className="w-5 h-5 sm:w-6 sm:h-6" />
          </button>
          <div className="flex items-center gap-2">
            <div className="w-6 h-6 bg-brand-500 rounded-md flex items-center justify-center shadow-sm">
              <Leaf className="w-3.5 h-3.5 text-white" />
            </div>
            <span className="font-bold text-white text-base sm:text-lg">AirGuard</span>
          </div>
          <div className="flex items-center gap-1.5">
            <div className={clsx('w-2 h-2 rounded-full', isOnline ? 'bg-brand-500' : 'bg-red-500')} title={isOnline ? 'Online' : 'Offline'} />
          </div>
        </header>

        {/* Offline banner */}
        {!isOnline && (
          <div className="bg-amber-500/10 border-b border-amber-500/20 px-3 sm:px-4 py-2 flex items-center gap-2 text-amber-400 text-xs sm:text-sm" role="alert">
            <WifiOff className="w-4 h-4 flex-shrink-0" aria-hidden="true" />
            <span className="truncate">Offline mode: Displaying last synced data.</span>
          </div>
        )}

        {/* Page content */}
        <main className="flex-1 overflow-y-auto pb-16 md:pb-0" id="main-content">
          <Outlet />
        </main>

        {/* Mobile Bottom Navigation Bar (touch-friendly for small screens) */}
        <nav
          className="md:hidden fixed bottom-0 left-0 right-0 h-14 bg-navy-900/95 backdrop-blur-md border-t border-white/[0.08] z-30 flex items-center justify-around px-1"
          aria-label="Mobile quick navigation"
        >
          {BOTTOM_NAV_ITEMS.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              aria-label={label}
              className={({ isActive }) =>
                clsx(
                  'flex flex-col items-center justify-center w-full h-full py-1 text-[10px] transition-colors',
                  isActive ? 'text-brand-400 font-semibold' : 'text-slate-400 hover:text-slate-200'
                )
              }
            >
              {({ isActive }) => (
                <>
                  <Icon className={clsx('w-4 h-4 mb-0.5', isActive ? 'text-brand-400' : 'text-slate-400')} />
                  <span className="truncate max-w-[56px] text-center">{label}</span>
                </>
              )}
            </NavLink>
          ))}
        </nav>
      </div>
    </div>
  )
}
