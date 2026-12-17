type Stats = { n:number; wins:number; net:number; avg:number; dd:number }
type Trade = { slot:string; entry:string; exit:string; price:number; out:number; month:string; key:string; reason:string; net:number; version:string }
type Results = {
  old:Stats; new:Stats; checks:Record<string,boolean>; weeks:number; lower:number
  recent:Trade[]; coverage?:[number,number]
}
export type Duel = {
  version:string; start:string; deadline:string; asOf:string; barsTo:string; expires:string
  status:'active'|'shadow'|'retired'; blocked:string[]; cost:number
  lessons:{key:string;n:number;losses:number;net:number;block:boolean}[]
  training:Results; validation:Results; monitor:Results|null; reasons:Record<string,number>
}
const stamp=(s:string)=>Date.parse(s.replace(' ','T')+':00+08:00')
export function active(d:Duel|null) {
  if (!d || d.status!=='active' || !(stamp(d.expires)>Date.now())) return false
  const v=d.validation
  return Date.parse(d.deadline+'T00:00:00+08:00')<=Date.now() &&
    v.old.n>=20 && v.new.n>=20 && v.weeks>=12 && v.lower>0 &&
    v.new.net>Math.max(v.old.net,0) && v.new.avg>v.old.avg && v.new.dd<=v.old.dd &&
    Object.keys(v.checks).length>=10 && Object.values(v.checks).every(x=>x===true)
}
let cache:{at:number;data:Duel}|null=null
export async function readDuel():Promise<Duel|null>{
  if(cache && Date.now()-cache.at<300000)return cache.data
  try{
    const r=await fetch('https://raw.githubusercontent.com/mrnielin-max/txf-advice-data/main/duel.json',{
      cache:'no-store',signal:AbortSignal.timeout(3500)})
    if(r.ok){
      const d=await r.json() as Duel
      if(d.version?.startsWith('TX2-') && Array.isArray(d.blocked) && d.validation?.checks && d.training?.old){
        cache={at:Date.now(),data:d}
        return d
      }
    }
  }catch{}
  return cache?.data??null
}
export function decide(d:Duel|null,phase:string,dir:string,score:number){
  const key=(phase.startsWith('日')?'日':'夜')+'盤·'+dir+(Math.abs(score)>=8?'·強':'·弱')
  const veto=!!d && d.blocked.includes(key) && (dir==='多'||dir==='空') && !phase.includes('休')
  return {key,veto,apply:veto && active(d)}
}
