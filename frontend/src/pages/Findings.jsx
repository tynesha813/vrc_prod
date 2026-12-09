import {useEffect,useState} from 'react'
import {Link} from 'react-router-dom'
export default function Findings(){
 const [data,setData]=useState(null),[error,setError]=useState(''),[filter,setFilter]=useState('all')
 const load=()=>fetch('/api/findings',{credentials:'include'}).then(r=>{if(!r.ok)throw Error('Unable to load findings');return r.json()}).then(setData).catch(e=>setError(e.message))
 useEffect(()=>{load()},[])
 async function update(f,status){
  const validation=status==='closed'?window.prompt('Enter closure validation evidence'):'';if(status==='closed'&&!validation?.trim())return
  try{const r=await fetch('/api/findings/'+f.id,{method:'PATCH',credentials:'include',headers:{'Content-Type':'application/json'},body:JSON.stringify({status,validation})});if(!r.ok)throw Error('Update failed');await load()}catch(e){setError(e.message)}
 }
 return <div className="p-6 max-w-6xl mx-auto space-y-4"><h1 className="text-xl font-semibold">Findings &amp; Remediation</h1>{error&&<p className="text-red-700">{error}</p>}{data&&<><div className="grid grid-cols-3 gap-3">{[['Open findings',data.open],['Overdue',data.overdue],['Suppliers with high / critical findings',data.high_critical_suppliers]].map(([n,v])=><div key={n} className="bg-white border rounded-xl p-4"><div className="text-sm">{n}</div><div className="text-2xl">{v}</div></div>)}</div><select className="border rounded p-2" value={filter} onChange={e=>setFilter(e.target.value)}>{['all','critical','high','medium','low'].map(s=><option key={s}>{s}</option>)}</select><div className="space-y-3">{data.findings.filter(f=>filter==='all'||f.severity===filter).map(f=><div key={f.id} className="bg-white border rounded-xl p-4"><div className="flex justify-between"><h2 className="font-semibold">{f.title}</h2><span className="uppercase text-sm">{f.severity}</span></div><Link className="underline text-sm" to={'/vendors/'+f.vendor_id}>{f.vendor_name}</Link><p className="text-sm my-2">{f.evidence}</p><p className="text-sm">Owner: {f.owner} · Due: {f.due_date} {f.overdue?'· Overdue':''} · {f.route} {f.escalation_required?'· Human escalation required':''}</p><select className="border rounded p-1 mt-2" value={f.status} onChange={e=>update(f,e.target.value)}>{['open','in_progress','pending_validation','closed'].map(s=><option key={s}>{s}</option>)}</select></div>)}</div></>}</div>
}
