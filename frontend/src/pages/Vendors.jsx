import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import {
  TierDot, StageBadge, SeverityBadge, Button, Modal,
  Field, Input, Select, Textarea, EmptyState
} from '../components/ui'

function AddVendorModal({ onClose, onCreated }) {
  const [form, setForm] = useState({
    name: '', domain: '', owner: '', stage: 'initial_review',
    monitoring_tier: 'medium', data_sensitivity_tier: 'none',
    is_ai_vendor: false, nda_signed: false, notes: '',
  })
  const [saving, setSaving] = useState(false)
  const set = (k, v) => setForm(f => ({ ...f, [k]: v }))

  async function submit() {
    if (!form.name.trim()) return
    setSaving(true)
    try {
      const vendor = await api.createVendor(form)
      onCreated(vendor)
    } finally { setSaving(false) }
  }

  return (
    <Modal title="Add vendor" onClose={onClose}>
      <Field label="Vendor name *">
        <Input value={form.name} onChange={e => set('name', e.target.value)} placeholder="e.g. Workday" autoFocus />
      </Field>
      <Field label="Domain">
        <Input value={form.domain} onChange={e => set('domain', e.target.value)} placeholder="e.g. workday.com" />
      </Field>
      <Field label="Owner (team / person)">
        <Input value={form.owner} onChange={e => set('owner', e.target.value)} placeholder="e.g. HR Ops" />
      </Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Monitoring tier">
          <Select value={form.monitoring_tier} onChange={e => set('monitoring_tier', e.target.value)}>
            <option value="low">Low — monthly scans</option>
            <option value="medium">Medium — weekly scans</option>
            <option value="high">High — daily scans</option>
          </Select>
        </Field>
        <Field label="Data sensitivity">
          <Select value={form.data_sensitivity_tier} onChange={e => set('data_sensitivity_tier', e.target.value)}>
            <option value="none">None</option>
            <option value="low">Low</option>
            <option value="medium">Medium</option>
            <option value="high">High — PII/PHI</option>
          </Select>
        </Field>
      </div>
      <Field label="Stage">
        <Select value={form.stage} onChange={e => set('stage', e.target.value)}>
          <option value="initial_review">Initial review</option>
          <option value="due_diligence">Due diligence</option>
          <option value="procurement">Procurement</option>
          <option value="privacy_review">Privacy review</option>
          <option value="provisioning">Provisioning</option>
          <option value="operational">Operational</option>
        </Select>
      </Field>
      <div className="flex gap-4 mb-4">
        <label className="flex items-center gap-2 text-sm text-gray-700 cursor-pointer">
          <input type="checkbox" checked={form.is_ai_vendor} onChange={e => set('is_ai_vendor', e.target.checked)} />
          AI vendor
        </label>
        <label className="flex items-center gap-2 text-sm text-gray-700 cursor-pointer">
          <input type="checkbox" checked={form.nda_signed} onChange={e => set('nda_signed', e.target.checked)} />
          NDA signed
        </label>
      </div>
      <Field label="Notes">
        <Textarea value={form.notes} onChange={e => set('notes', e.target.value)} placeholder="What does this vendor do?" />
      </Field>
      <div className="flex justify-end gap-2 mt-2">
        <Button onClick={onClose} variant="ghost">Cancel</Button>
        <Button onClick={submit} variant="primary" disabled={saving || !form.name.trim()}>
          {saving ? 'Saving…' : 'Add vendor'}
        </Button>
      </div>
    </Modal>
  )
}

export default function Vendors() {
  const [vendors, setVendors] = useState([])
  const [loading, setLoading] = useState(true)
  const [showAdd, setShowAdd] = useState(false)
  const [search, setSearch] = useState('')
  const navigate = useNavigate()

  useEffect(() => {
    api.vendors().then(v => { setVendors(v); setLoading(false) })
  }, [])

  const filtered = vendors.filter(v =>
    v.name.toLowerCase().includes(search.toLowerCase()) ||
    (v.domain || '').toLowerCase().includes(search.toLowerCase()) ||
    (v.owner || '').toLowerCase().includes(search.toLowerCase())
  )

  function onCreated(vendor) {
    setShowAdd(false)
    navigate(`/vendors/${vendor.id}`)
  }

  return (
    <div className="p-6 max-w-6xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-lg font-medium text-gray-900">Vendors</h1>
          <p className="text-sm text-gray-400 mt-0.5">{vendors.length} total</p>
        </div>
        <Button variant="primary" onClick={() => setShowAdd(true)}>+ Add vendor</Button>
      </div>

      <div className="mb-4">
        <input
          type="search"
          placeholder="Search by name, domain, or owner…"
          value={search}
          onChange={e => setSearch(e.target.value)}
          className="w-full max-w-sm text-sm border border-gray-200 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-brand-500/30"
        />
      </div>

      {loading ? (
        <div className="text-sm text-gray-400 p-8">Loading…</div>
      ) : filtered.length === 0 ? (
        <EmptyState icon="🏢" title="No vendors found" subtitle="Add your first vendor to get started" />
      ) : (
        <div className="bg-white border border-gray-200 rounded-xl overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-sm">
              <thead>
                <tr className="border-b border-gray-100">
                  <th className="text-left text-xs font-medium text-gray-400 px-4 py-3">Vendor</th>
                  <th className="text-left text-xs font-medium text-gray-400 px-4 py-3">Stage</th>
                  <th className="text-left text-xs font-medium text-gray-400 px-4 py-3">Tiers</th>
                  <th className="text-left text-xs font-medium text-gray-400 px-4 py-3">Owner</th>
                  <th className="text-left text-xs font-medium text-gray-400 px-4 py-3">Signals</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map(v => {
                  const sigs = v.open_signals || {}
                  return (
                    <tr
                      key={v.id}
                      className="border-b border-gray-50 last:border-0 hover:bg-gray-50 cursor-pointer transition-colors"
                      onClick={() => navigate(`/vendors/${v.id}`)}
                    >
                      <td className="px-4 py-3">
                        <div className="font-medium text-gray-900 flex items-center gap-2">
                          {v.name}
                          {v.is_ai_vendor && (
                            <span className="text-xs px-1.5 py-0.5 bg-brand-50 text-brand-700 rounded font-medium">AI</span>
                          )}
                        </div>
                        <div className="text-xs text-gray-400">{v.domain || '—'}</div>
                      </td>
                      <td className="px-4 py-3"><StageBadge stage={v.stage} /></td>
                      <td className="px-4 py-3">
                        <div className="flex flex-col gap-1">
                          <div className="flex items-center gap-1.5 text-xs text-gray-500">
                            <TierDot tier={v.monitoring_tier} type="monitoring" />
                            Monitor: {v.monitoring_tier}
                          </div>
                          <div className="flex items-center gap-1.5 text-xs text-gray-500">
                            <TierDot tier={v.data_sensitivity_tier} type="data" />
                            Data: {v.data_sensitivity_tier}
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-xs text-gray-500">{v.owner || '—'}</td>
                      <td className="px-4 py-3">
                        <div className="flex gap-1.5">
                          {sigs.urgent > 0 && <SeverityBadge severity="urgent" />}
                          {sigs.review > 0 && <SeverityBadge severity="review" />}
                          {!sigs.urgent && !sigs.review && (
                            <span className="text-xs text-gray-300">—</span>
                          )}
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {showAdd && <AddVendorModal onClose={() => setShowAdd(false)} onCreated={onCreated} />}
    </div>
  )
}
