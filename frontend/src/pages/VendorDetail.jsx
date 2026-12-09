import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { api } from '../api'
import AssessmentV2 from './AssessmentV2'
import {
  SeverityBadge, TierDot, StageBadge, Button, Modal,
  Field, Input, Select, Textarea, EmptyState, relDate
} from '../components/ui'

const TABS = ['signals', 'access', 'attestations', 'doc review', 'assessment v2', 'events']

function SignalsTab({ signals, vendorId, onRefresh }) {
  const open = signals.filter(s => !s.reviewed)
  const closed = signals.filter(s => s.reviewed)
  const [reviewing, setReviewing] = useState(null)
  const [resolution, setResolution] = useState('')

  async function submitReview() {
    await api.reviewSignal(reviewing.id, { reviewed_by: 'user', resolution })
    setReviewing(null); setResolution(''); onRefresh()
  }

  return (
    <div>
      {open.length === 0 ? (
        <EmptyState icon="✓" title="No open signals" subtitle="Posture looks clean" />
      ) : (
        open.map(s => (
          <div key={s.id} className="flex gap-3 py-3 border-b border-gray-50 last:border-0">
            <div className="pt-0.5 flex-shrink-0"><SeverityBadge severity={s.severity} /></div>
            <div className="flex-1 min-w-0">
              <div className="text-sm font-medium text-gray-800">{s.title}</div>
              <div className="text-xs text-gray-500 mt-0.5 leading-relaxed">{s.detail}</div>
              <div className="text-xs text-gray-300 mt-1">{s.source} · {relDate(s.detected_at)}</div>
            </div>
            <Button size="sm" onClick={() => setReviewing(s)}>Review</Button>
          </div>
        ))
      )}
      {closed.length > 0 && (
        <div className="mt-4">
          <div className="text-xs font-medium text-gray-400 mb-2">Closed</div>
          {closed.map(s => (
            <div key={s.id} className="flex gap-3 py-2 border-b border-gray-50 last:border-0 opacity-50">
              <div className="text-xs text-gray-400 line-through">{s.title}</div>
              <div className="ml-auto text-xs text-gray-300">{s.reviewed_by}</div>
            </div>
          ))}
        </div>
      )}
      {reviewing && (
        <Modal title="Mark as reviewed" onClose={() => setReviewing(null)}>
          <div className="text-sm text-gray-700 mb-4">{reviewing.title}</div>
          <Field label="Resolution note">
            <Textarea
              value={resolution}
              onChange={e => setResolution(e.target.value)}
              placeholder="e.g. Cert renewal confirmed with vendor — closes automatically on next scan"
              autoFocus
            />
          </Field>
          <div className="flex justify-end gap-2">
            <Button onClick={() => setReviewing(null)} variant="ghost">Cancel</Button>
            <Button onClick={submitReview} variant="primary">Mark reviewed</Button>
          </div>
        </Modal>
      )}
    </div>
  )
}

function AccessTab({ integrations }) {
  const scopeColors = {
    read:  'bg-green-50 text-green-700 border-green-200',
    write: 'bg-amber-50 text-amber-700 border-amber-200',
    admin: 'bg-red-50 text-red-700 border-red-200',
  }
  if (integrations.length === 0) {
    return <EmptyState icon="🔌" title="No access snapshots" subtitle="Record an integration to start drift monitoring" />
  }
  return (
    <div>
      {integrations.map(i => (
        <div key={i.id} className="flex items-center gap-3 py-3 border-b border-gray-50 last:border-0">
          <div className="flex-1">
            <div className="flex items-center gap-2">
              <span className="text-sm font-medium text-gray-800">{i.system_name}</span>
              {i.is_admin && (
                <span className="text-xs px-1.5 py-0.5 bg-red-50 text-red-600 border border-red-200 rounded font-medium">admin</span>
              )}
              {i.baseline_locked && (
                <span className="text-xs text-gray-300" title="Baseline locked">🔒</span>
              )}
            </div>
            <div className="text-xs text-gray-400 mt-0.5">{i.description || i.access_type}</div>
          </div>
          <span className={`text-xs px-2 py-0.5 rounded-full border font-medium ${scopeColors[i.scope] || scopeColors.read}`}>
            {i.scope}
          </span>
          <span className="text-xs text-gray-400">{i.access_type}</span>
        </div>
      ))}
      <div className="mt-4 p-3 bg-gray-50 rounded-lg text-xs text-gray-500">
        🔒 Baseline locked integrations are the drift reference. Unlocked snapshots are compared against them.
      </div>
    </div>
  )
}

function AttestationsTab({ attestations, vendor, onRefresh }) {
  const required = [
    { type: 'dpa_on_file',            label: 'DPA on file',              show: vendor.requires_dpa },
    { type: 'deletion_confirmed',     label: 'Deletion SLA confirmed',   show: vendor.requires_deletion_sla },
    { type: 'subprocessor_list_reviewed', label: 'Subprocessor list reviewed', show: vendor.data_sensitivity_tier === 'high' },
    { type: 'ai_data_handling_confirmed', label: 'AI data handling confirmed',  show: vendor.is_ai_vendor },
    { type: 'annual_security_review', label: 'Annual security review',   show: true },
  ].filter(c => c.show)

  return (
    <div>
      {required.map(ctrl => {
        const a = attestations.find(x => x.attestation_type === ctrl.type)
        let statusEl
        if (!a) statusEl = <span className="text-xs text-gray-300">not set</span>
        else if (a.is_overdue) statusEl = <span className="text-xs text-red-500 font-medium">overdue</span>
        else if (a.is_expiring_soon) statusEl = <span className="text-xs text-amber-500 font-medium">expiring</span>
        else if (a.confirmed) statusEl = <span className="text-xs text-green-600 font-medium">✓ confirmed</span>
        else statusEl = <span className="text-xs text-gray-400">pending</span>

        return (
          <div key={ctrl.type} className="flex items-center py-3 border-b border-gray-50 last:border-0 gap-3">
            <div className={`w-4 h-4 rounded-full border-2 flex-shrink-0 ${a?.confirmed ? 'bg-green-500 border-green-500' : 'border-gray-200'}`} />
            <div className="flex-1">
              <div className="text-sm text-gray-700">{ctrl.label}</div>
              {a?.confirmed_by && <div className="text-xs text-gray-400">{a.confirmed_by}</div>}
              {a?.expiry_date && <div className="text-xs text-gray-400">Expires {a.expiry_date.slice(0, 10)}</div>}
            </div>
            {statusEl}
          </div>
        )
      })}
    </div>
  )
}

function DocReviewTab({ vendor }) {
  const [file, setFile]       = useState(null)
  const [docType, setDocType] = useState('soc2')
  const [loading, setLoading] = useState(false)
  const [result, setResult]   = useState(null)
  const [error, setError]     = useState(null)

  async function submit() {
    if (!file) return
    setLoading(true); setError(null); setResult(null)
    try {
      const r = await api.reviewDoc(vendor.id, docType, file)
      setResult(r)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const statusColors = {
    covered:         'text-green-600 bg-green-50',
    partial:         'text-amber-600 bg-amber-50',
    not_covered:     'text-red-600 bg-red-50',
    not_applicable:  'text-gray-400 bg-gray-50',
  }

  return (
    <div>
      <div className="mb-5">
        <div className="text-xs text-gray-500 mb-3">
          Upload a SOC 2, pentest summary, or trust portal document. Claude will review it against your TPRM control checklist and surface gaps.
        </div>
        <div className="flex gap-3 items-end">
          <Field label="Document type">
            <Select value={docType} onChange={e => setDocType(e.target.value)} className="!w-40">
              <option value="soc2">SOC 2 Type II</option>
              <option value="pentest">Penetration test</option>
              <option value="iso27001">ISO 27001</option>
              <option value="dpa">DPA</option>
              <option value="trust">Trust portal export</option>
              <option value="other">Other</option>
            </Select>
          </Field>
          <div className="flex-1">
            <Field label="File (PDF or text)">
              <input
                type="file"
                accept=".pdf,.txt,.md,.html"
                onChange={e => setFile(e.target.files[0])}
                className="text-xs text-gray-500 w-full"
              />
            </Field>
          </div>
          <div className="mb-4">
            <Button variant="primary" onClick={submit} disabled={!file || loading}>
              {loading ? 'Reviewing…' : 'Review document'}
            </Button>
          </div>
        </div>
        {error && <div className="text-xs text-red-500 mt-2">{error}</div>}
      </div>

      {result && (
        <div>
          <div className="bg-gray-50 rounded-lg p-4 mb-4">
            <div className="flex items-center justify-between mb-2">
              <div className="text-sm font-medium">Coverage score</div>
              <div className={`text-lg font-medium ${result.coverage_score >= 70 ? 'text-green-600' : result.coverage_score >= 40 ? 'text-amber-600' : 'text-red-600'}`}>
                {result.coverage_score}%
              </div>
            </div>
            <p className="text-xs text-gray-600 leading-relaxed">{result.summary}</p>
          </div>

          {result.gaps?.length > 0 && (
            <div className="mb-4">
              <div className="text-xs font-medium text-red-600 mb-2">Key gaps</div>
              {result.gaps.map((g, i) => (
                <div key={i} className="text-xs text-gray-600 flex gap-2 mb-1.5">
                  <span className="text-red-400 flex-shrink-0">✗</span> {g}
                </div>
              ))}
            </div>
          )}

          {result.key_findings?.length > 0 && (
            <div className="mb-4">
              <div className="text-xs font-medium text-green-600 mb-2">Key findings</div>
              {result.key_findings.map((f, i) => (
                <div key={i} className="text-xs text-gray-600 flex gap-2 mb-1.5">
                  <span className="text-green-500 flex-shrink-0">✓</span> {f}
                </div>
              ))}
            </div>
          )}

          {result.recommended_followup && (
            <div className="bg-blue-50 rounded-lg p-3 mb-4">
              <div className="text-xs font-medium text-blue-700 mb-1">Recommended follow-up</div>
              <div className="text-xs text-blue-600">{result.recommended_followup}</div>
            </div>
          )}

          <div className="text-xs font-medium text-gray-400 mb-2">Control-by-control breakdown</div>
          <div className="border border-gray-100 rounded-lg overflow-hidden">
            {result.controls?.map(c => (
              <div key={c.id} className="flex gap-3 px-3 py-2.5 border-b border-gray-50 last:border-0">
                <span className={`text-xs px-1.5 py-0.5 rounded font-medium flex-shrink-0 ${statusColors[c.status] || statusColors.not_covered}`}>
                  {c.status?.replace('_', ' ')}
                </span>
                <div className="flex-1 min-w-0">
                  <div className="text-xs font-medium text-gray-700">{c.id} — {c.name}</div>
                  {c.gap && <div className="text-xs text-red-500 mt-0.5">{c.gap}</div>}
                  {c.evidence && <div className="text-xs text-gray-400 mt-0.5 italic truncate">{c.evidence}</div>}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

function EventsTab({ events, vendorId, onRefresh }) {
  const [closing, setClosing] = useState(null)
  const [outcome, setOutcome] = useState('')

  async function submitClose() {
    await api.closeEvent(closing.id, { completed_by: 'user', outcome })
    setClosing(null); setOutcome(''); onRefresh()
  }

  if (events.length === 0) {
    return <EmptyState icon="📋" title="No events logged" subtitle="Events are created when significant changes occur" />
  }

  return (
    <div>
      {events.map(e => (
        <div key={e.id} className="flex gap-3 py-3 border-b border-gray-50 last:border-0">
          <div className={`w-2 h-2 rounded-full mt-1.5 flex-shrink-0 ${e.review_completed ? 'bg-green-400' : 'bg-amber-400'}`} />
          <div className="flex-1">
            <div className="text-sm font-medium text-gray-800">{e.title}</div>
            <div className="text-xs text-gray-500 mt-0.5 leading-relaxed">{e.detail}</div>
            <div className="text-xs text-gray-300 mt-1">{e.event_type} · {relDate(e.occurred_at)}</div>
            {e.outcome && <div className="text-xs text-gray-500 mt-1 italic">Outcome: {e.outcome}</div>}
          </div>
          {!e.review_completed && e.review_required && (
            <Button size="sm" onClick={() => setClosing(e)}>Close</Button>
          )}
        </div>
      ))}
      {closing && (
        <Modal title="Close event" onClose={() => setClosing(null)}>
          <div className="text-sm text-gray-700 mb-4">{closing.title}</div>
          <Field label="Outcome / resolution">
            <Textarea
              value={outcome}
              onChange={e => setOutcome(e.target.value)}
              placeholder="What was decided or done?"
              autoFocus
            />
          </Field>
          <div className="flex justify-end gap-2">
            <Button onClick={() => setClosing(null)} variant="ghost">Cancel</Button>
            <Button onClick={submitClose} variant="primary">Close event</Button>
          </div>
        </Modal>
      )}
    </div>
  )
}

export default function VendorDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [vendor, setVendor]   = useState(null)
  const [loading, setLoading] = useState(true)
  const [tab, setTab]         = useState('signals')
  const [scanning, setScanning] = useState(false)

  async function load() {
    setLoading(true)
    const v = await api.vendor(id)
    setVendor(v); setLoading(false)
  }

  useEffect(() => { load() }, [id])

  async function triggerScan() {
    setScanning(true)
    await api.triggerScan(id)
    setTimeout(() => { load(); setScanning(false) }, 8000)
  }

  if (loading) return <div className="p-8 text-sm text-gray-400">Loading…</div>
  if (!vendor)  return <div className="p-8 text-sm text-gray-400">Vendor not found</div>

  const openSignals  = (vendor.signals || []).filter(s => !s.reviewed)
  const urgentCount  = openSignals.filter(s => s.severity === 'urgent').length
  const pendingEvents = (vendor.events || []).filter(e => !e.review_completed && e.review_required).length

  return (
    <div className="p-6 max-w-4xl mx-auto">
      {/* Header */}
      <div className="flex items-start justify-between mb-5">
        <div>
          <button onClick={() => navigate('/vendors')} className="text-xs text-gray-400 hover:text-gray-600 mb-2 flex items-center gap-1">
            ← Vendors
          </button>
          <h1 className="text-xl font-medium text-gray-900 flex items-center gap-2">
            {vendor.name}
            {vendor.is_ai_vendor && (
              <span className="text-xs px-2 py-0.5 bg-brand-50 text-brand-700 rounded-full font-medium">AI vendor</span>
            )}
          </h1>
          <div className="text-sm text-gray-400 mt-0.5">{vendor.domain || 'No domain'} · {vendor.owner || 'No owner'}</div>
        </div>
        <div className="flex items-center gap-2">
          {urgentCount > 0 && (
            <SeverityBadge severity="urgent" />
          )}
          <StageBadge stage={vendor.stage} />
          <Button onClick={triggerScan} disabled={scanning || !vendor.domain} size="sm">
            {scanning ? 'Scanning…' : '↺ Scan now'}
          </Button>
        </div>
      </div>

      {/* Tier pills */}
      <div className="flex gap-2 mb-5 flex-wrap">
        {[
          { icon: '●', label: `Monitor: ${vendor.monitoring_tier}`, tier: vendor.monitoring_tier },
          { icon: '●', label: `Data: ${vendor.data_sensitivity_tier}`, tier: vendor.data_sensitivity_tier },
          vendor.scan_frequency_days && { label: `Scan every ${vendor.scan_frequency_days}d` },
          vendor.uar_frequency_days  && { label: `UAR every ${vendor.uar_frequency_days}d` },
          vendor.nda_signed          && { label: 'NDA signed' },
          vendor.dpa_on_file         && { label: 'DPA on file' },
        ].filter(Boolean).map((p, i) => (
          <div key={i} className="flex items-center gap-1.5 text-xs text-gray-500 bg-gray-50 px-3 py-1 rounded-full border border-gray-100">
            {p.tier && <TierDot tier={p.tier} type="monitoring" />}
            {p.label}
          </div>
        ))}
      </div>

      {/* Tabs */}
      <div className="border-b border-gray-100 mb-0 overflow-x-auto">
        <div className="flex gap-0 w-max min-w-full">
          {TABS.map(t => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={`flex-shrink-0 whitespace-nowrap px-4 py-2.5 text-sm capitalize border-b-2 transition-colors ${
                tab === t
                  ? 'border-brand-700 text-gray-900 font-medium'
                  : 'border-transparent text-gray-400 hover:text-gray-600'
              }`}
            >
              {t}
              {t === 'signals'    && openSignals.length > 0   && ` (${openSignals.length})`}
              {t === 'events'     && pendingEvents > 0          && ` (${pendingEvents})`}
            </button>
          ))}
        </div>
      </div>

      <div className="bg-white border border-gray-200 border-t-0 rounded-b-xl p-4">
        {tab === 'assessment v2' && <AssessmentV2 key={vendor.id} vendor={vendor} />}
        {tab === 'signals'     && <SignalsTab      signals={vendor.signals || []}           vendorId={id} onRefresh={load} />}
        {tab === 'access'      && <AccessTab       integrations={vendor.integrations || []} />}
        {tab === 'attestations'&& <AttestationsTab attestations={vendor.attestations || []} vendor={vendor} onRefresh={load} />}
        {tab === 'doc review'  && <DocReviewTab    vendor={vendor} />}
        {tab === 'events'      && <EventsTab       events={vendor.events || []}             vendorId={id} onRefresh={load} />}
      </div>

      {vendor.notes && (
        <div className="mt-4 p-4 bg-gray-50 rounded-xl text-sm text-gray-600 leading-relaxed">
          <span className="text-xs text-gray-400 font-medium block mb-1">Notes</span>
          {vendor.notes}
        </div>
      )}
    </div>
  )
}
