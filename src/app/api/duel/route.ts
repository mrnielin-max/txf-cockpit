import {readDuel,active} from '@/lib/duel'
export const dynamic='force-dynamic'
export async function GET(){
  const d=await readDuel()
  return Response.json(d?{...d,live:active(d)}:null,{status:d?200:503,headers:{'Cache-Control':'no-store'}})
}
