import {useState} from 'react'
export default function AssessmentV2({vendor}){
 const [file,setFile]=useState(null),[criticality,setCriticality]=useState(''),[result,setResult]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState('')
 const [reviews,setReviews]=useState({}),[submitted,setSubmitted]=useState(null)
 function edit(id,patch){setReviews(old=>({...old,[id]:{...old[id],...patch}}))}
 async function submit(){
  setBusy(true);setError('')
  try{
   const decisions=result.decisions.filter(x=>x.decision.finding_present===true).map(x=>({control_id:x.control_id,...reviews[x.control_id]}))
   const r=await fetch('/api/assessment-v2/'+encodeURIComponent(vendor.id)+'/'+result.assessment_id+'/submit',{method:'POST',credentials:'include',headers:{'Content-Type':'application/json'},body:JSON.stringify({decisions})})
   const data=await r.json();if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:'Check all dispositions and dates');setSubmitted(data)
  }catch(e){setError(e.message)}finally{setBusy(false)}
 }
 async function run(){
  setBusy(true);setError('');setResult(null);setSubmitted(null);setReviews({})
  try{
   const source=await file.text()
   const r=await fetch('/api/assessment-v2/'+encodeURIComponent(vendor.id),{method:'POST',credentials:'include',headers:{'Content-Type':'application/json'},body:JSON.stringify({source,supplier_criticality:criticality})})
   const data=await r.json();if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:'Assessment request rejected');setResult(data)
   if(!data.quarantine)setReviews(Object.fromEntries(data.decisions.filter(x=>x.decision.finding_present===true).map(x=>[x.control_id,{action:'',severity:x.decision.finding_severity||'medium',comments:'',owner:'Supplier owner',due_date:''}])))
  }catch(e){setError(e.message)}finally{setBusy(false)}
 }
 function renderDecision({control_id,decision:d}){
 const e=result.evidence.find(x=>x.control_id===control_id)
 return <div key={control_id} className="border rounded p-3"><div className="flex flex-wrap gap-3 text-sm"><strong>{control_id}</strong><span>Coverage: {d.coverage}</span><span>Finding: {d.finding_severity||'None established'}</span><span>Provisional residual risk: {d.residual_risk}</span></div>{e?.quote&&<p className="text-sm mt-2">{e.quote}</p>}<p className="text-xs mt-2">{d.human_escalation_required?'Human review required · ':''}{d.rule_ids?.join(', ')}</p>{d.routes?.length>0&&<p className="text-xs">Escalation indicated: {d.routes.join(', ')} (not sent)</p>}
 {reviews[control_id]&&<fieldset disabled={busy||!!submitted} className="mt-3 border-t pt-3 space-y-2">
 <div className="flex flex-wrap gap-2">
 <select aria-label="Disposition" className="border rounded p-2" value={reviews[control_id].action} onChange={e=>edit(control_id,{action:e.target.value})}><option value="">Select disposition</option><option value="validate">Validate finding</option><option value="override">Override severity</option><option value="reject">Reject finding</option><option value="observation">Retain as observation</option></select>
 {reviews[control_id].action==='override'&&<select aria-label="Severity" className="border rounded p-2" value={reviews[control_id].severity} onChange={e=>edit(control_id,{severity:e.target.value})}>{['low','medium','high','critical'].map(s=><option key={s}>{s}</option>)}</select>}
 <input aria-label="Remediation owner" className="border rounded p-2" value={reviews[control_id].owner} onChange={e=>edit(control_id,{owner:e.target.value})}/>
 <input aria-label="Target remediation date" type="date" className="border rounded p-2" value={reviews[control_id].due_date} onChange={e=>edit(control_id,{due_date:e.target.value})}/>
 </div><textarea aria-label="Assessor rationale" placeholder="Assessor comments / override rationale" className="border rounded p-2 w-full" value={reviews[control_id].comments} onChange={e=>edit(control_id,{comments:e.target.value})}/>
 </fieldset>}</div>
 }
 return <div className="space-y-4"><h2 className="font-medium">Evidence assessment V2</h2><p className="text-sm text-gray-500">Synthetic text evidence only. Results require assessor validation.</p><div className="flex flex-wrap gap-3 items-center"><input type="file" accept=".txt" disabled={busy} onChange={e=>{setFile(e.target.files[0]);setResult(null)}}/><select className="border rounded p-2" value={criticality} disabled={busy} onChange={e=>{setCriticality(e.target.value);setResult(null)}}><option value="">Business criticality</option>{['low','medium','high'].map(s=><option key={s}>{s}</option>)}</select><button className="bg-gray-900 text-white rounded px-4 py-2 disabled:opacity-50" disabled={!file||!criticality||busy} onClick={run}>{busy?'Assessing…':'Run assessment'}</button></div>{error&&<p className="text-red-700 text-sm">{error}</p>}{result?.quarantine&&<div className="border border-red-200 rounded p-4 text-red-800">Quarantined: {result.reason}. {result.validation_detail}</div>}{result&&!result.quarantine&&<div className="space-y-2"><p className="text-sm font-medium">{submitted?'Assessment submitted':'Provisional results — no findings saved'}</p><h3 className="font-medium text-sm">Provisional findings ({result.decisions.filter(x=>x.decision.finding_present===true).length})</h3>{result.decisions.filter(x=>x.decision.finding_present===true).map(renderDecision)}<h3 className="font-medium text-sm">Other assessed controls</h3>{result.decisions.filter(x=>x.decision.finding_present!==true&&x.decision.coverage!=='unknown').map(renderDecision)}<details className="border rounded p-3"><summary className="cursor-pointer text-sm">Insufficient evidence ({result.decisions.filter(x=>x.decision.finding_present!==true&&x.decision.coverage==='unknown').length})</summary><p className="text-xs my-2">Unknown coverage is not an established control failure.</p>{result.decisions.filter(x=>x.decision.finding_present!==true&&x.decision.coverage==='unknown').map(renderDecision)}</details>{submitted?<p className="text-green-700 text-sm">Submitted: {submitted.finding_ids.length} findings saved. <a href="/findings" className="underline">Open findings register</a></p>:<button className="bg-gray-900 text-white rounded px-4 py-2 disabled:opacity-50" disabled={busy||!result.assessment_id||Object.values(reviews).some(x=>!x.action||!x.due_date||!x.owner.trim()||(x.action!=='validate'&&!x.comments.trim()))} onClick={submit}>Finalize &amp; submit assessment</button>}</div>}</div>
}
