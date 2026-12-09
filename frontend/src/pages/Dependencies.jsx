import {useEffect,useState} from 'react'
import {Link} from 'react-router-dom'
export default function Dependencies(){
 const [data,setData]=useState(null),[error,setError]=useState(''),[selected,setSelected]=useState('')
 useEffect(()=>{fetch('/api/dependencies',{credentials:'include'}).then(r=>{if(!r.ok)throw Error('Unable to load dependencies');return r.json()}).then(d=>{setData(d);setSelected(d.providers[0]?.provider||'')}).catch(e=>setError(e.message))},[])
 if(error)return <div className="p-6 text-red-700">{error}</div>
 if(!data)return <div className="p-6">Loading dependencies...</div>
 const group=data.providers.find(g=>g.provider===selected)
 const links=group?.relationships||[]
 const card='bg-white border border-gray-200 rounded-xl p-4'
 return <div className="p-6 max-w-6xl mx-auto space-y-4">
 <h1 className="text-xl font-semibold">Dependency &amp; Concentration Risk</h1>
 <p className="text-sm text-gray-500">Stored downstream relationships. Potential exposure, not confirmed disruption. Synthetic evidence is explicitly labeled.</p>
 <div className="grid grid-cols-3 gap-3">{[['Suppliers',data.supplier_count],['Downstream providers',data.providers.length],['Shared providers',data.providers.filter(g=>g.supplier_count>1).length]].map(([n,v])=><div className={card} key={n}>{n}<div className="text-2xl">{v}</div></div>)}</div>
 <div className={card}><h2 className="font-semibold">Provider concentration</h2>{data.providers.map(g=><button key={g.provider} onClick={()=>setSelected(g.provider)} className="block w-full text-left mt-4"><div className="flex justify-between text-sm"><span>{g.provider}</span><span>{g.supplier_count} suppliers · {g.concentration_pct}%</span></div><div className="h-3 rounded bg-gray-100"><div className="h-3 rounded" style={{width:g.concentration_pct+'%',background:selected===g.provider?'#5145a8':'#94a3b8'}}/></div></button>)}</div>
 {group&&<div className={card}><h2 className="font-semibold">Potential blast radius: {group.provider}</h2><p className="text-sm">{group.supplier_count} linked suppliers; {group.unvalidated_alternative_count} without validated alternatives.</p>
 <svg viewBox={'0 0 700 '+Math.max(80,links.length*30+20)} className="w-full" role="img" aria-label="Downstream dependency graph"><rect x="5" y="10" width="210" height="40" rx="6" fill="#e2e8f0"/><text x="15" y="35" fontSize="12">{group.provider}</text>{links.map((r,i)=><g key={i}><line x1="215" y1="30" x2="350" y2={20+i*30} stroke="#94a3b8"/><rect x="350" y={8+i*30} width="340" height="25" rx="4" fill="#f1f5f9"/><text x="360" y={25+i*30} fontSize="12">{r.vendor_name}</text></g>)}</svg>
 <table className="w-full text-sm text-left"><thead><tr><th>Supplier</th><th>Monitoring tier</th><th>Alternative</th><th>Evidence</th></tr></thead><tbody>{links.map((r,i)=><tr key={i} className="border-t"><td className="py-2"><Link className="underline" to={'/vendors/'+r.vendor_id}>{r.vendor_name}</Link></td><td>{r.monitoring_tier}</td><td>{r.alternative}</td><td>{r.evidence}</td></tr>)}</tbody></table></div>}
 </div>
}
