import type {Body} from './BodyEditor'

export type SceneBody = Body & {celestial?: '行星' | '卫星'}
export type BodyRole = 'core'|'galaxy'|'management-star'|'planet'|'moon'
export type VisibleBody = {id:string; ownerId?:string; name:string; role:BodyRole; xyz:[number,number,number]; color:string}
export function stableValue(id:string) {
  let h = 2166136261
  for (let i=0;i<id.length;i++) h = Math.imul(h ^ id.charCodeAt(i),16777619)
  return (h >>> 0) / 4294967296
}
const clamp=(n:number)=>Math.max(0,Math.min(100,Number.isFinite(n)?n:50))
export function projectBodies(bodies:readonly SceneBody[], scopeId:string):VisibleBody[] {
  const scope=bodies.find(b=>b.id===scopeId)
  const out:VisibleBody[]=[]
  if(!scope) out.push({id:'',name:'认知核心',role:'core',xyz:[0,0,0],color:'#f9cf88'})
  else if(scope.kind==='星系') out.push({id:'management-star:'+scope.id,ownerId:scope.id,name:scope.name+' · 管理恒星',role:'management-star',xyz:[0,0,0],color:'#ffce83'})
  else out.push({id:scope.id,ownerId:scope.id,name:scope.name,role:scope.celestial==='卫星'?'moon':'planet',xyz:[0,0,0],color:scope.color})
  for(const b of bodies) {
    if(b.parent!==(scope?.id??'')) continue
    const h=stableValue(b.id), x=clamp(b.x), y=clamp(b.y)
    const angle=Math.PI*2*((x/100)*.81+h*.47)
    const r=6.2+y*.075+(stableValue(b.id+':lane')-.5)*2.2
    const xyz:[number,number,number]=scope ? [Math.cos(angle)*r,(stableValue(b.id+':height')-.5)*2,Math.sin(angle)*r] :
      [Math.cos(angle)*r,Math.sin(angle)*r*.62,(h-.5)*2]
    const role:BodyRole=b.kind==='星系'?'galaxy':b.celestial==='卫星'||(b.celestial!=='行星'&&scope?.kind==='天体')?'moon':'planet'
    out.push({id:b.id,ownerId:b.id,name:b.name,role,xyz,color:b.color})
  }
  return out
}

