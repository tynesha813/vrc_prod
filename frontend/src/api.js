const BASE = '/api'

async function req(path, opts = {}) {
  const headers = { 'Content-Type': 'application/json', ...opts.headers }
  const res = await fetch(BASE + path, {
    headers,
    credentials: 'include',
    ...opts,
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Request failed')
  }
  if (res.status === 204) return null
  return res.json()
}

export const api = {
  register:      (body)              => req('/auth/register', { method: 'POST', body: JSON.stringify(body) }),
  login:         (body)              => req('/auth/login', { method: 'POST', body: JSON.stringify(body) }),
  logout:        ()                  => req('/auth/logout', { method: 'POST' }),
  me:            ()                  => req('/auth/me'),
  stats: ()                          => req('/stats'),
  vendors:       (params = '')       => req(`/vendors${params}`),
  vendor:        (id)                => req(`/vendors/${id}`),
  createVendor:  (body)              => req('/vendors', { method: 'POST', body: JSON.stringify(body) }),
  updateVendor:  (id, body)          => req(`/vendors/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteVendor:  (id)                => req(`/vendors/${id}`, { method: 'DELETE' }),
  signals:       (params = '')       => req(`/signals${params}`),
  reviewSignal:  (id, body)          => req(`/signals/${id}/review`, { method: 'POST', body: JSON.stringify(body) }),
  triggerScan:   (vendorId)          => req(`/scans/${vendorId}`, { method: 'POST' }),
  events:        (params = '')       => req(`/events${params}`),
  createEvent:   (body)              => req('/events', { method: 'POST', body: JSON.stringify(body) }),
  closeEvent:    (id, body)          => req(`/events/${id}/close`, { method: 'POST', body: JSON.stringify(body) }),
  attestations:  (vendorId)          => req(`/attestations?vendor_id=${vendorId}`),
  createAttestation: (body)          => req('/attestations', { method: 'POST', body: JSON.stringify(body) }),
  confirmAttestation: (id, body)     => req(`/attestations/${id}/confirm`, { method: 'POST', body: JSON.stringify(body) }),
  reviewDoc: async (vendorId, docType, file) => {
    const form = new FormData()
    form.append('vendor_id', vendorId)
    form.append('doc_type', docType)
    form.append('file', file)
    const res = await fetch(BASE + '/attestations/review-doc', { method: 'POST', body: form, credentials: 'include' })
    if (!res.ok) throw new Error('Doc review failed')
    return res.json()
  },
}
