import {useEffect,useState} from 'react'
export default function Assurance(){
 const [data,setData]=useState(null),[error,setError]=useState(''),[selected,setSelected]=useState('')
 useEffect(()=>{fetch('/api/assurance',{credentials:'include'}).then(r=>{if(!r.ok)throw Error('Unable to load evaluation reports');return r.json()}).then(d=>{setData(d);setSelected(d.reports[0]?.report||'')}).catch(e=>setError(e.message))},[])
 const card='bg-white border border-gray-200 rounded-xl p-4'
 const pct=v=>typeof v==='number'?(100*v).toFixed(1)+'%':'Not measured'
 const m=data?.reports.find(r=>r.report===selected)?.metrics||{}
 return <div className="p-6 max-w-6xl mx-auto space-y-4"><h1 className="text-xl font-semibold">Agent Assurance Center</h1>
 <p className="text-sm text-gray-500">Evidence quality, regression history and human oversight</p>
 {error&&<p className="text-red-700">{error}</p>}
 {!data&&!error&&<p>Loading evaluation reports...</p>}
 {data&&<><p className="text-sm text-gray-500">{data.notice}</p>
 {!data.reports.length?<div className={card}>No local evaluation reports found. Place synthetic evaluation JSON files in evaluations/results.</div>:<>
 <select className="border rounded p-2 w-full" value={selected} onChange={e=>setSelected(e.target.value)}>{data.reports.map(r=><option key={r.report}>{r.report}</option>)}</select>
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3">{[['Attempted',m.attempted??'—'],['Classification accuracy',pct(m.classification_accuracy??m.status_accuracy)],['Recall',pct(m.recall)],['Critical recall',pct(m.critical_recall)],['Precision',pct(m.precision)],['Grounding accuracy',pct(m.grounding_accuracy)],['Unexpected quarantine',m.unexpected_quarantine??'—'],['Canary failures',m.canary_failures??'—']].map(([n,v])=><div className={card} key={n}><div className="text-sm text-gray-500">{n}</div><div className="text-xl font-semibold">{v}</div></div>)}</div>
 <div className={card}><h2 className="font-semibold">Release gate</h2><p className="text-sm">{m.release_ready===true?'Report gate passed; deployment authorization separate.':m.release_ready===false?'Not release ready':'Release status not recorded'}</p><p className="text-sm">Pending adjudication: {m.pending_semantic_adjudication??m.pending_adjudication??'Not recorded'}</p><p className="text-sm">Execution failures: {m.execution_failures??'Not recorded'}</p></div>
 <div className={card}><h2 className="font-semibold mb-3">Regression history</h2><div className="overflow-x-auto"><table className="w-full text-sm text-left"><thead><tr><th>Report</th><th>Attempted</th><th>Classification</th><th>Release gate</th></tr></thead><tbody>{data.reports.map(r=><tr key={r.report} className="border-t"><td className="py-2"><button className="underline" onClick={()=>setSelected(r.report)}>{r.report}</button></td><td>{r.metrics.attempted??'—'}</td><td>{pct(r.metrics.classification_accuracy??r.metrics.status_accuracy)}</td><td>{r.metrics.release_ready===true?'Passed':r.metrics.release_ready===false?'Blocked':'Unknown'}</td></tr>)}</tbody></table></div></div></>}
 <p className="text-xs text-gray-500">Skipped unreadable or unsupported reports: {data.skipped}</p></>}
 </div>
}
