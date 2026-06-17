import { clsx } from 'clsx'

export function SeverityBadge({ severity, className }) {
  const map = {
    urgent:        'bg-red-50 text-red-700 border-red-200',
    review:        'bg-amber-50 text-amber-700 border-amber-200',
    informational: 'bg-blue-50 text-blue-700 border-blue-200',
  }
  const icons = { urgent: '⚠', review: '◷', informational: '○' }
  return (
    <span className={clsx(
      'inline-flex items-center gap-1 text-xs font-medium px-2 py-0.5 rounded-full border',
      map[severity] || map.informational, className
    )}>
      <span aria-hidden>{icons[severity]}</span>
      {severity}
    </span>
  )
}

export function TierDot({ tier, type }) {
  const colors = { high: 'bg-red-400', medium: 'bg-amber-400', low: 'bg-green-500', none: 'bg-gray-300' }
  const label = type === 'monitoring' ? `Monitor: ${tier}` : `Data: ${tier}`
  return (
    <span
      className={clsx('inline-block w-2 h-2 rounded-full flex-shrink-0', colors[tier] || colors.none)}
      title={label}
      aria-label={label}
    />
  )
}

export function StageBadge({ stage }) {
  const labels = {
    initial_review: 'Initial review',
    due_diligence:  'Due diligence',
    procurement:    'Procurement',
    privacy_review: 'Privacy review',
    provisioning:   'Provisioning',
    operational:    'Operational',
    offboarding:    'Offboarding',
    terminated:     'Terminated',
  }
  const colors = {
    initial_review: 'bg-gray-100 text-gray-600',
    due_diligence:  'bg-blue-50 text-blue-700',
    operational:    'bg-green-50 text-green-700',
    terminated:     'bg-red-50 text-red-600',
  }
  return (
    <span className={clsx(
      'text-xs px-2 py-0.5 rounded-full font-medium',
      colors[stage] || 'bg-gray-100 text-gray-600'
    )}>
      {labels[stage] || stage}
    </span>
  )
}

export function Card({ children, className, onClick }) {
  return (
    <div
      className={clsx(
        'bg-white border border-gray-200 rounded-xl',
        onClick && 'cursor-pointer hover:border-gray-300 transition-colors',
        className
      )}
      onClick={onClick}
    >
      {children}
    </div>
  )
}

export function StatCard({ label, value, color }) {
  const colors = {
    red:    'text-red-600',
    amber:  'text-amber-600',
    green:  'text-green-600',
    default:'text-gray-900',
  }
  return (
    <div className="bg-gray-50 rounded-lg p-4">
      <div className="text-xs text-gray-500 mb-1">{label}</div>
      <div className={clsx('text-2xl font-medium', colors[color] || colors.default)}>{value}</div>
    </div>
  )
}

export function Button({ children, onClick, variant = 'default', size = 'md', disabled, className, type = 'button' }) {
  const variants = {
    default:  'border border-gray-200 bg-white text-gray-700 hover:bg-gray-50',
    primary:  'border border-brand-700 bg-brand-700 text-white hover:bg-brand-900',
    danger:   'border border-red-200 bg-red-50 text-red-700 hover:bg-red-100',
    ghost:    'border-transparent bg-transparent text-gray-500 hover:bg-gray-50',
  }
  const sizes = {
    sm: 'text-xs px-2.5 py-1',
    md: 'text-sm px-3 py-1.5',
    lg: 'text-sm px-4 py-2',
  }
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={clsx(
        'inline-flex items-center gap-1.5 rounded-lg font-medium transition-colors disabled:opacity-50',
        variants[variant], sizes[size], className
      )}
    >
      {children}
    </button>
  )
}

export function Modal({ title, children, onClose }) {
  return (
    <div className="fixed inset-0 bg-black/30 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-xl border border-gray-200 w-full max-w-md shadow-xl">
        <div className="flex items-center justify-between px-5 py-4 border-b border-gray-100">
          <h2 className="text-sm font-medium">{title}</h2>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600 text-lg leading-none">✕</button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  )
}

export function Field({ label, children }) {
  return (
    <div className="mb-4">
      <label className="block text-xs text-gray-500 mb-1.5 font-medium">{label}</label>
      {children}
    </div>
  )
}

export function Input({ ...props }) {
  return (
    <input
      className="w-full text-sm border border-gray-200 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-500"
      {...props}
    />
  )
}

export function Select({ children, ...props }) {
  return (
    <select
      className="w-full text-sm border border-gray-200 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-500 bg-white"
      {...props}
    >
      {children}
    </select>
  )
}

export function Textarea({ ...props }) {
  return (
    <textarea
      className="w-full text-sm border border-gray-200 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-500 resize-none"
      rows={3}
      {...props}
    />
  )
}

export function EmptyState({ icon = '📋', title, subtitle }) {
  return (
    <div className="flex flex-col items-center justify-center py-12 text-center">
      <div className="text-3xl mb-3" aria-hidden>{icon}</div>
      <div className="text-sm font-medium text-gray-700 mb-1">{title}</div>
      {subtitle && <div className="text-xs text-gray-400 max-w-xs">{subtitle}</div>}
    </div>
  )
}

export function relDate(iso) {
  if (!iso) return '—'
  const diff = Math.round((Date.now() - new Date(iso)) / 86400000)
  if (diff === 0) return 'today'
  if (diff === 1) return '1d ago'
  if (diff < 30) return `${diff}d ago`
  if (diff < 365) return `${Math.round(diff / 30)}mo ago`
  return `${Math.round(diff / 365)}y ago`
}
