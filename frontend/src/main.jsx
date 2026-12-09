import { StrictMode, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route, NavLink, Navigate } from 'react-router-dom'
import './index.css'
import { AuthProvider, useAuth } from './context/AuthContext'
import Findings from './pages/Findings'
import Assurance from './pages/Assurance'
import Dependencies from './pages/Dependencies'
import Dashboard from './pages/Dashboard'
import Vendors from './pages/Vendors'
import VendorDetail from './pages/VendorDetail'
import Login from './pages/Login'
import Register from './pages/Register'

function Nav({ open, onClose }) {
  const { user, logout } = useAuth()
  const links = [
    { to: '/',        label: 'Overview' },
    { to: '/vendors', label: 'Vendors'  },
    { to: '/dependencies', label: 'Dependency Risk' },
    { to: '/assurance', label: 'Agent Assurance' },
    { to: '/findings', label: 'Findings' },
  ]
  return (
    <>
      {open && (
        <div
          className="fixed inset-0 bg-black/30 z-40 md:hidden"
          onClick={onClose}
        />
      )}
      <nav
        className={`h-screen w-52 bg-gray-950 flex flex-col border-r border-gray-800 fixed left-0 top-0 z-50 transform transition-transform duration-200 ease-in-out md:translate-x-0 ${
          open ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="px-5 py-5 border-b border-gray-800 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-lg bg-brand-700 flex items-center justify-center flex-shrink-0">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="white">
                <path d="M12 1L3 5v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-6.45 9-12V5l-9-4z"/>
              </svg>
            </div>
            <div>
              <div className="text-xs font-semibold text-white">Vendor Risk</div>
              <div className="text-xs text-gray-500">Center</div>
            </div>
          </div>
          <button
            onClick={onClose}
            className="md:hidden text-gray-500 hover:text-gray-300 text-lg leading-none"
            aria-label="Close menu"
          >
            ✕
          </button>
        </div>
        <div className="flex-1 px-3 py-4">
          {links.map(l => (
            <NavLink
              key={l.to}
              to={l.to}
              end={l.to === '/'}
              onClick={onClose}
              className={({ isActive }) =>
                `flex items-center px-3 py-2 rounded-lg text-sm mb-0.5 transition-colors ${
                  isActive
                    ? 'bg-gray-800 text-white font-medium'
                    : 'text-gray-400 hover:text-gray-200 hover:bg-gray-900'
                }`
              }
            >
              {l.label}
            </NavLink>
          ))}
        </div>
        <div className="px-5 py-4 border-t border-gray-800">
          {user && (
            <div className="mb-2 text-xs text-gray-400 truncate">{user.email}</div>
          )}
          <button
            onClick={logout}
            className="text-xs text-gray-500 hover:text-gray-300 transition-colors"
          >
            Sign out
          </button>
          <div className="text-xs text-gray-700 mt-1">VRC v1.0</div>
        </div>
      </nav>
    </>
  )
}

function MobileHeader({ onOpenNav }) {
  return (
    <div className="md:hidden sticky top-0 z-30 flex items-center gap-3 px-4 py-3 bg-white border-b border-gray-200">
      <button
        onClick={onOpenNav}
        className="text-gray-600 hover:text-gray-900 text-xl leading-none"
        aria-label="Open menu"
      >
        ☰
      </button>
      <span className="text-sm font-semibold text-gray-900">Vendor Risk Center</span>
    </div>
  )
}

function ProtectedApp() {
  const { user, checkingSession } = useAuth()
  const [mobileNavOpen, setMobileNavOpen] = useState(false)

  if (checkingSession) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-gray-50">
        <div className="text-sm text-gray-400">Loading...</div>
      </div>
    )
  }

  if (!user) {
    return (
      <Routes>
        <Route path="/login"    element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="*"         element={<Navigate to="/login" replace />} />
      </Routes>
    )
  }

  return (
    <div className="flex min-h-screen bg-gray-50">
      <Nav open={mobileNavOpen} onClose={() => setMobileNavOpen(false)} />
      <main className="flex-1 min-w-0 md:ml-52 min-h-screen">
        <MobileHeader onOpenNav={() => setMobileNavOpen(true)} />
        <Routes>
          <Route path="/"            element={<Dashboard />} />
          <Route path="/vendors"     element={<Vendors />} />
          <Route path="/dependencies" element={<Dependencies />} />
          <Route path="/assurance" element={<Assurance />} />
          <Route path="/findings" element={<Findings />} />
          <Route path="/vendors/:id" element={<VendorDetail />} />
          <Route path="*"            element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  )
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ProtectedApp />
      </AuthProvider>
    </BrowserRouter>
  )
}

createRoot(document.getElementById('root')).render(
  <StrictMode><App /></StrictMode>
)
