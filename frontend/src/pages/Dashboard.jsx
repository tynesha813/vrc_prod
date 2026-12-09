import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { SeverityBadge, StatCard, TierDot, StageBadge, relDate, EmptyState } from '../components/ui'

export default function Dashboard() {
  const [findings, setFindings] = useState(null)
  const [stats, setStats]     = useState(null)
  const [signals, setSignals] = useState([])
  const [events, setEvents]   = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetch('/api/findings', {credentials:'include'}).then(r => { if (!r.ok) throw Error('Findings unavailable'); return r.json() }).then(setFindings).catch(() => setFindings(null))
    Promise.all([
      api.stats(),
      api.signals('?reviewed=false&limit=50'),
      api.events('?pending=true'),
    ]).then(([s, sig, ev]) => {
      setStats(s); setSignals(sig); setEvents(ev); setLoading(false)
    }).catch(() => setLoading(false))
  }, [])

  if (loading) return <div className="p-8 text-sm text-gray-400">Loading...</div>

  const urgent = signals.filter(s => s.severity === 'urgent')
  const review = signals.filter(s => s.severity === 'review')

  return (
    <div className="p-6 max-w-6xl mx-auto">
      <div className="mb-6">
        <h1 className="text-lg font-medium text-gray-900">Overview</h1>
        <p className="text-sm text-gray-400 mt-0.5">
          {new Date().toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' })}
        </p>
      </div>

      {/* Stats row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
        <StatCard label="Total vendors"   value={stats?.vendor_count ?? '—'} />
        <StatCard label="Urgent signals"  value={stats?.signals_by_severity?.urgent ?? 0}  color="red" />
        <StatCard label="Needs review"    value={stats?.signals_by_severity?.review ?? 0}   color="amber" />
        <StatCard label="Open events"     value={stats?.pending_events ?? 0} />
      </div>

      <div className="mb-6">
        <div className="flex justify-between items-center mb-2">
          <h2 className="text-sm font-medium">Remediation priorities</h2>
          <Link to="/findings" className="text-xs text-blue-600">Open findings register</Link>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <Link to="/findings"><StatCard label="Open findings" value={findings?.open ?? '—'} /></Link>
          <Link to="/findings"><StatCard label="High / critical suppliers" value={findings?.high_critical_suppliers ?? '—'} color="red" /></Link>
          <Link to="/findings"><StatCard label="Overdue remediation" value={findings?.overdue ?? '—'} color="red" /></Link>
          <Link to="/findings"><StatCard label="Due within 30 days" value={findings ? findings.findings.filter(f => f.status !== 'closed' && !f.overdue && f.due_date <= new Date(Date.now()+30*86400000).toISOString().slice(0,10)).length : '—'} color="amber" /></Link>
        </div>
        {!findings && <p className="text-xs text-gray-500 mt-2">Findings data unavailable.</p>}
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Urgent signal queue */}
        <div className="lg:col-span-2">
          <div className="bg-white border border-gray-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-gray-100 flex items-center justify-between">
              <h2 className="text-sm font-medium">Signal queue</h2>
              <span className="text-xs text-gray-400">{signals.length} open</span>
            </div>
            {signals.length === 0 ? (
              <EmptyState icon="✓" title="All clear" subtitle="No open signals" />
            ) : (
              <div>
                {[...urgent, ...review, ...signals.filter(s => s.severity === 'informational')]
                  .slice(0, 20)
                  .map(s => (
                  <div key={s.id} className="px-4 py-3 border-b border-gray-50 last:border-0 flex gap-3">
                    <div className="pt-0.5">
                      <SeverityBadge severity={s.severity} />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="text-xs font-medium text-gray-800 truncate">{s.title}</div>
                      <div className="text-xs text-gray-400 mt-0.5 flex gap-2">
                        <span className="font-medium text-gray-600">{s.vendor_name}</span>
                        <span>·</span>
                        <span>{s.source}</span>
                        <span>·</span>
                        <span>{relDate(s.detected_at)}</span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Open events */}
        <div>
          <div className="bg-white border border-gray-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-gray-100 flex items-center justify-between">
              <h2 className="text-sm font-medium">Events needing review</h2>
              <span className="text-xs text-gray-400">{events.length}</span>
            </div>
            {events.length === 0 ? (
              <EmptyState icon="✓" title="No open events" />
            ) : (
              events.map(e => (
                <div key={e.id} className="px-4 py-3 border-b border-gray-50 last:border-0">
                  <div className="text-xs font-medium text-gray-800 mb-0.5">{e.title}</div>
                  <div className="text-xs text-gray-400">
                    <span className="font-medium text-gray-600">{e.vendor_name}</span>
                    {' · '}{relDate(e.occurred_at)}
                  </div>
                </div>
              ))
            )}
          </div>

          {/* Vendor stage breakdown */}
          {stats?.vendors_by_stage && (
            <div className="bg-white border border-gray-200 rounded-xl overflow-hidden mt-4">
              <div className="px-4 py-3 border-b border-gray-100">
                <h2 className="text-sm font-medium">Vendors by stage</h2>
              </div>
              {Object.entries(stats.vendors_by_stage).map(([stage, count]) => (
                <div key={stage} className="px-4 py-2.5 border-b border-gray-50 last:border-0 flex items-center justify-between">
                  <StageBadge stage={stage} />
                  <span className="text-sm font-medium text-gray-700">{count}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
