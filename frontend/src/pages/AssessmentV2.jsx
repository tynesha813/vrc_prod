import {useState} from 'react'
export default function AssessmentV2({vendor}){
 const [file,setFile]=useState(null),[criticality,setCriticality]=useState(''),[result,setResult]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState('')
 async function run(){
  setBusy(true);setError('');setResult(null)
  try{
   const source=await file.text()
   const r=await fetch('/api/assessment-v2/'+encodeURIComponent(vendor.id),{method:'POST',credentials:'include',headers:{'Content-Type':'application/json'},body:JSON.stringify({source,supplier_criticality:criticality})})
   const data=await r.json();if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:'Assessment request rejected');setResult(data)
  }catch(e){setError(e.message)}finally{setBusy(false)}
 }
 return <div className="space-y-4"><h2 className="font-medium">Evidence assessment V2</h2><p className="text-sm text-gray-500">Synthetic text evidence only. Results require assessor validation.</p><div className="flex flex-wrap gap-3 items-center"><input type="file" accept=".txt" disabled={busy} onChange={e=>{setFile(e.target.files[0]);setResult(null)}}/><select className="border rounded p-2" value={criticality} disabled={busy} onChange={e=>{setCriticality(e.target.value);setResult(null)}}><option value="">Business criticality</option>{['low','medium','high'].map(s=><option key={s}>{s}</option>)}</select><button className="bg-gray-900 text-white rounded px-4 py-2 disabled:opacity-50" disabled={!file||!criticality||busy} onClick={run}>{busy?'Assessing…':'Run assessment'}</button></div>{error&&<p className="text-red-700 text-sm">{error}</p>}{result?.quarantine&&<div className="border border-red-200 rounded p-4 text-red-800">Quarantined: {result.reason}. {result.validation_detail}</div>}{result&&!result.quarantine&&<div className="space-y-2"><p className="text-sm font-medium">Provisional results — no findings saved</p>{result.decisions.map(({control_id,decision:d})=>{const e=result.evidence.find(x=>x.control_id===control_id);return <div key={control_id} className="border rounded p-3"><div className="flex flex-wrap gap-3 text-sm"><strong>{control_id}</strong><span>Coverage: {d.coverage}</span><span>Finding: {d.finding_severity||'None established'}</span><span>Residual risk: {d.residual_risk}</span></div>{e?.quote&&<p className="text-sm mt-2">{e.quote}</p>}<p className="text-xs mt-2">{d.human_escalation_required?'Human review required · ':''}{d.rule_ids?.join(', ')}</p></div>})}</div>}</div>
}
