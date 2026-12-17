'use client'
import {useEffect,useState} from 'react'
import type {Duel} from '@/lib/duel'
const muted={color:'#9daec1',fontSize:13}
const points=(n:number)=>n.toLocaleString('zh-TW',{maximumFractionDigits:1})
export default function DuelPanel(){
 const [d,set]=useState<(Duel&{live:boolean})|null>(null)
 const [failure,fail]=useState(false)
 useEffect(()=>{
   let open=true
   async function load(){
     try{
       const res=await fetch('/api/duel',{cache:'no-store'})
       if(!res.ok)throw Error()
       const data=await res.json()
       if(open){set(data);fail(false)}
     }catch{if(open)fail(true)}
   }
   load()
   const timer=setInterval(load,300000)
   return ()=>{open=false;clearInterval(timer)}
 },[])
 const result=(v:Duel['training'])=><div style={{overflowX:'auto'}}>
   <table style={{width:'100%',minWidth:510,textAlign:'right',lineHeight:2.2,fontVariantNumeric:'tabular-nums'}}>
     <thead style={muted}><tr>{['版本','成交','獲利筆數','淨點數','平均點數','最大回撤'].map(k=><th key={k}>{k}</th>)}</tr></thead>
     <tbody>{[v.old,v.new].map((r,i)=><tr key={i} style={{color:i?'#79c0ff':'#dbe6ef'}}><td>{i?'新版':'舊版'}</td><td>{r.n}</td><td>{r.wins}</td>
       {[r.net,r.avg,r.dd].map((n,j)=><td key={j}>{r.n?points(n):'—'}</td>)}</tr>)}</tbody>
   </table>
 </div>
 const ledger=(v:Duel['training'])=><details><summary>最近成交 · 每版最多 5 筆</summary>
 {v.recent.map(x=><div key={x.version+x.slot} style={muted}>{x.version} · {x.key} · TX {x.month} · {x.entry} @ {x.price} → {x.exit} @ {x.out} · {x.reason} · {points(x.net)} 點</div>)}</details>
 return <section style={{background:'#111a24',border:'1px solid #32475e',borderRadius:12,padding:20,color:'#e6edf3',lineHeight:1.85,fontSize:14,margin:'16px 0'}}>
   <div style={{display:'flex',justifyContent:'space-between',flexWrap:'wrap',gap:8}}>
    <strong style={{fontSize:17}}>台指期波段復盤　／　新舊版對照</strong>
    <b style={{color:'#65dbb6'}}>{failure?'資料暫時無法同步':!d?'讀取中…':d.live?'新版已啟用 · 舊版持續對照':d.status==='retired'?'本輪未採用 · 舊版執行':d.status==='active'?'報告失效 · 退回舊版':'舊版執行 · 新版模擬'}</b>
   </div>
   {d&&<>
    <div style={muted}>{d.version}　驗證自 {d.start} 至 {d.deadline} 之前 · 台北時間 · TX 行情至 {d.barsTo} · 每日收盤後更新</div>
    <div style={{padding:'12px 14px',background:'#19283a',margin:'12px 0',borderRadius:8}}>
    新版暫停進場的情境　<b style={{color:'#ffcf82'}}>{d.blocked.join('、')||'尚無'}</b>
    <div style={muted}>只過濾每 30 分鐘的新進場建議，既有部位維持原出場條件。強訊號為舊版分數絕對值 ≥ 8。</div></div>
    <b>獨立驗證 · {d.validation.weeks} 個交易週</b>
    {result(d.validation)}
    {!d.validation.old.n&&<div style={muted}>尚無符合條件的已結束交易。訓練結果不計入升級。</div>}
    <details open><summary>升級條件　{Object.values(d.validation.checks).filter(Boolean).length} / {Object.keys(d.validation.checks).length}</summary>
    <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fit,minmax(235px,1fr))',gap:4,margin:'8px 0'}}>
    {Object.entries(d.validation.checks).map(([k,ok])=><span key={k} style={{color:ok?'#65dbb6':'#a6b8cb'}}>{ok?'✓':'○'}　{k}</span>)}</div>
    <div style={muted}>已存／預期時段 {d.validation.coverage?.join(' / ')} · 週淨利差平均減 2.58 倍標準誤 {d.validation.weeks>1?points(d.validation.lower)+' 點':'待累積'}</div>
    </details>
    {Object.keys(d.reasons).length>0&&<div style={muted}>未列入成交　{Object.entries(d.reasons).map(([k,n])=>k+' '+n).join(' · ')}</div>}
    {ledger(d.validation)}
    {d.monitor&&<><b>啟用後追蹤</b>{result(d.monitor)}</>}
    <details><summary>歷史錯誤與訓練回放 · 僅供建立規則</summary>
    <p style={muted}>各情境各自模擬單口，樣本不可相加。至少 4 筆、虧損比例 ≥ 70%，去掉最大虧損後仍虧損才暫停。舊快照缺合約代碼時按月份推估，僅限訓練。</p>
    {d.lessons.map(x=><div key={x.key} style={{color:x.block?'#ffcf82':'#b1c0d2'}}>{x.key}　虧損 {x.losses} / {x.n}　淨 {points(x.net)} 點　{x.block?'模擬觀望':'保留'}</div>)}
    {result(d.training)}{ledger(d.training)}</details>
    <details><summary>模擬與退回規則</summary><div style={muted}>
      期交所 TX 同月合約逐筆彙成分鐘線，訊號下一分鐘起 30 分鐘內進場，不疊單。依快照停損與目標，單口觸及目標全出，同分鐘先算停損，進場分鐘不算停利。到期按最後一分鐘收盤，來回成本假設 {d.cost} 點。回溯、過時與行情不足的紀錄排除。<br/>
      期滿全數通過才切換。啟用後舊版滿 5 筆，若新版淨利較低或回撤較大即退回。報告過期也用舊版。均為模擬，不代表實際成交。
    </div></details>
   </>}
 </section>
}
