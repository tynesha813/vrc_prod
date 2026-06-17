import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route, NavLink, useLocation } from 'react-router-dom'
import './index.css'
import Dashboard from './pages/Dashboard'
import Vendors from './pages/Vendors'
import VendorDetail from './pages/VendorDetail'

function Nav() {
  const links = [
    { to: '/',        label: 'Overview' },
    { to: '/vendors', label: 'Vendors'  },
  ]
  return (
    <nav className="h-screen w-52 bg-gray-950 flex flex-col border-r border-gray-800 fixed left-0 top-0">
      <div className="px-5 py-5 border-b border-gray-800">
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
      </div>
      <div className="flex-1 px-3 py-4">
        {links.map(l => (
          <NavLink
            key={l.to}
            to={l.to}
            end={l.to === '/'}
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
        <div className="text-xs text-gray-600">VRC v1.0</div>
      </div>
    </nav>
  )
}

function App() {
  return (
    <BrowserRouter>
      <div className="flex min-h-screen bg-gray-50">
        <Nav />
        <main className="flex-1 ml-52 min-h-screen">
          <Routes>
            <Route path="/"              element={<Dashboard />} />
            <Route path="/vendors"       element={<Vendors />} />
            <Route path="/vendors/:id"   element={<VendorDetail />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  )
}

createRoot(document.getElementById('root')).render(
  <StrictMode><App /></StrictMode>
)
