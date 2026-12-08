import { useState, useEffect } from 'react'
import DemoCenter from '../demo/DemoCenter'
import { api } from '../api'
import { SeverityBadge, StatCard, TierDot, StageBadge, relDate, EmptyState } from '../components/ui'

export default function Dashboard() {
  const [demo, setDemo] = useState(false)
  const [stats, setStats]     = useState(null)
  const [signals, setSignals] = useState([])
  const [events, setEvents]   = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([
      api.stats(),
      api.signals('?reviewed=false&limit=50'),
      api.events('?pending=true'),
    ]).then(([s, sig, ev]) => {
      setStats(s); setSignals(sig); setEvents(ev); setLoading(false)
    }).catch(() => setLoading(false))
  }, [])

  if (demo) return <><div className="px-6 pt-4"><button className="text-sm underline" onClick={()=>setDemo(false)}>Return to live overview</button></div><DemoCenter /></>

  if (loading) return <div className="p-8 text-sm text-gray-400">Loading...</div>

  const urgent = signals.filter(s => s.severity === 'urgent')
  const review = signals.filter(s => s.severity === 'review')

  return (
    <div className="p-6 max-w-6xl mx-auto">
      <div className="mb-6">
        <div className="flex justify-between items-center"><h1 className="text-lg font-medium text-gray-900">Overview</h1><button className="border rounded-lg px-3 py-2 text-sm" onClick={()=>setDemo(true)}>Open synthetic demo</button></div>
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
