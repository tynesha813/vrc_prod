import { useState } from 'react'
import data from './portfolio.json'

export default function DemoCenter() {
  const [tab,setTab]=useState('Portfolio')
  const [query,setQuery]=useState('')
  const [risk,setRisk]=useState('all')
  const [dep,setDep]=useState(data.dependencies[0].id)
  const [selected,setSelected]=useState(null)
  const vendors=data.vendors
  const affected=vendors.filter(v=>v.dependencies.includes(dep))
  const card='bg-white border border-gray-200 rounded-xl p-4'
  const levels=['critical','high','medium','low']
  const colors={critical:'#b91c1c',high:'#b45309',medium:'#a16207',low:'#15803d'}
  return <section className="p-6 max-w-6xl mx-auto space-y-4">
    <h1 className="text-xl font-semibold">VRC Demonstration Center</h1>
    <p className="text-sm text-amber-700">{data.notice} Risk labels and relationships are seeded, not calculated assessments.</p>
    <nav className="flex flex-wrap gap-2">{['Portfolio','Dependencies','Agent Assurance'].map(t=><button key={t} onClick={()=>setTab(t)} className={'border rounded-lg px-4 py-2 text-sm '+(tab===t?'bg-gray-900 text-white':'bg-white')}>{t}</button>)}</nav>
    {tab==='Portfolio' && <>
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        <div className={card}>Suppliers<div className="text-2xl">{vendors.length}</div></div>
        {levels.map(l=><div className={card} key={l}><span className="capitalize">{l}</span><div className="text-2xl" style={{color:colors[l]}}>{vendors.filter(v=>v.risk===l).length}</div></div>)}
      </div>
      <div className={card}><h2 className="font-medium mb-3">Supplier inventory</h2>
      <div className="flex gap-3 mb-3"><input className="border rounded p-2 w-full" placeholder="Search suppliers or scenarios" value={query} onChange={e=>setQuery(e.target.value)}/><select className="border rounded p-2" value={risk} onChange={e=>setRisk(e.target.value)}>{['all',...levels].map(l=><option key={l}>{l}</option>)}</select></div>
      <div className="overflow-x-auto"><table className="w-full text-sm text-left"><thead><tr>{['Supplier','Category','Risk','Lifecycle','Scenario'].map(h=><th key={h} className="p-2">{h}</th>)}</tr></thead><tbody>{vendors.filter(v=>(risk==='all'||v.risk===risk)&&Object.values(v).join(' ').toLowerCase().includes(query.toLowerCase())).map(v=><tr key={v.id} className="border-t"><td className="p-2"><button className="underline text-left" onClick={()=>setSelected(v)}>{v.name}</button></td><td className="p-2">{v.category}</td><td className="p-2 capitalize" style={{color:colors[v.risk]}}>{v.risk}</td><td className="p-2">{v.stage.replaceAll('_',' ')}</td><td className="p-2">{v.scenario}</td></tr>)}</tbody></table></div></div>
      {selected&&<div className={card}><button className="float-right underline" onClick={()=>setSelected(null)}>Close</button><h2 className="font-semibold">{selected.name}</h2><p>{selected.scenario}</p><p className="text-sm mt-2">Synthetic downstream relationships: {selected.dependencies.map(id=>data.dependencies.find(d=>d.id===id)?.name).join(', ')}</p></div>}
    </>}
    {tab==='Dependencies'&&<>
      <div className={card}><h2 className="font-semibold">Shared dependency concentration</h2>{data.dependencies.map(d=>{const count=vendors.filter(v=>v.dependencies.includes(d.id)).length;return <button key={d.id} onClick={()=>setDep(d.id)} className="block w-full text-left mt-3"><div className="flex justify-between text-sm"><span>{d.name}</span><span>{count}/{vendors.length}</span></div><div className="bg-gray-100 rounded h-3"><div className="h-3 rounded" style={{width:100*count/vendors.length+'%',background:d.id===dep?'#b45309':'#64748b'}}/></div></button>})}</div>
      <div className={card}><h2 className="font-semibold">Potential blast radius: {data.dependencies.find(d=>d.id===dep)?.name}</h2><p className="text-sm">{affected.length} direct suppliers linked; {affected.filter(v=>['high','critical'].includes(v.risk)).length} seeded high/critical risk suppliers. Alternative: {data.dependencies.find(d=>d.id===dep)?.alternative}.</p>
      <svg viewBox={'0 0 700 '+Math.max(100,affected.length*30+30)} className="w-full" role="img" aria-label="Selected downstream dependency and linked suppliers"><rect x="10" y="15" width="200" height="42" rx="6" fill="#e2e8f0"/><text x="20" y="40" fontSize="12">{data.dependencies.find(d=>d.id===dep)?.name}</text>{affected.map((v,i)=><g key={v.id}><line x1="210" y1="36" x2="350" y2={30+i*30} stroke="#94a3b8"/><rect x="350" y={17+i*30} width="340" height="26" rx="4" fill="#f1f5f9"/><text x="360" y={34+i*30} fontSize="12" fill={colors[v.risk]}>{v.name}</text></g>)}</svg><p className="text-xs text-gray-500">Direct relationships only; potential exposure does not establish actual disruption.</p></div>
    </>}
    {tab==='Agent Assurance'&&<div className={card}><h2 className="font-semibold">Agent evaluation history</h2><p className="text-sm text-gray-500">Historical synthetic evaluation snapshots, not live metrics.</p><table className="w-full text-sm mt-3"><thead><tr><th className="text-left">Run</th><th>Correct / processed</th><th>Attempted</th></tr></thead><tbody>{[['V1 baseline',9,11,12],['V1.1 development',12,12,12],['V1.1 held-out',7,8,8],['V2 initial',8,10,12],['V2 latest',10,11,12]].map(([n,c,p,a])=><tr key={n} className="border-t"><td className="py-3">{n}</td><td className="text-center">{c}/{p} ({(100*c/p).toFixed(1)}%)</td><td className="text-center">{a}</td></tr>)}</tbody></table><h3 className="font-semibold mt-4 text-red-700">Release not approved</h3><p className="text-sm">Latest V2: one unexpected quarantine, 11 pending semantic adjudications, unresolved severity and escalation discrepancies. Prior confirmed unit tests: 35/35. Independent validation pending.</p></div>}
  </section>
}
