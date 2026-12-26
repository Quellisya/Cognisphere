import type {HydrologyProtection} from './V2RHydrology'

export type ProtectionScope={path:string;planetId:string;workspaceId?:string}
export type ProtectionView={workspaceId:string;planetId:string;revision:string;footprints:HydrologyProtection}
const MAX_CHART=.95*Math.PI*36000
const INVALID='水文保护数据与当前工作区不一致，请重试。'

/** Treat the response as scoped, anonymous geometry only. Invalid entries
 * fail the whole snapshot rather than silently dropping a protected parcel. */
export function checkedProtection(value:unknown,scope:ProtectionScope):ProtectionView{
  if(!value||typeof value!=='object')throw Error(INVALID)
  const v=value as Record<string,unknown>
  if(typeof v.workspaceId!=='string'||!v.workspaceId.length||v.workspaceId.length>256||v.planetId!==scope.planetId||
    (scope.workspaceId!==undefined&&v.workspaceId!==scope.workspaceId)||typeof v.revision!=='string'||!(/^[a-f0-9]{64}$/i).test(v.revision)||
    !Array.isArray(v.footprints)||v.footprints.length>100000)throw Error(INVALID)
  const points=new Map<string,{x:number;z:number}>()
  for(const p of v.footprints){
    if(!p||typeof p!=='object'||typeof p.x!=='number'||typeof p.z!=='number'||!Number.isFinite(p.x)||!Number.isFinite(p.z)||Math.hypot(p.x,p.z)>=MAX_CHART)throw Error(INVALID)
    const x=p.x===0?0:p.x,z=p.z===0?0:p.z
    points.set(x+':'+z,Object.freeze({x,z}))
  }
  const footprints=Object.freeze([...points.values()].sort((a,b)=>a.x-b.x||a.z-b.z))
  return Object.freeze({workspaceId:v.workspaceId,planetId:scope.planetId,revision:v.revision,footprints})
}
export function sameProtection(a:ProtectionView,b:ProtectionView){
  return a.workspaceId===b.workspaceId&&a.planetId===b.planetId&&a.revision===b.revision&&a.footprints.length===b.footprints.length&&
    a.footprints.every((p,i)=>p.x===b.footprints[i].x&&p.z===b.footprints[i].z)
}
export async function readHydrologyProtection(scope:ProtectionScope,token:string,signal?:AbortSignal):Promise<ProtectionView>{
  const response=await fetch('/api/v2/surface/hydrology-protection',{method:'POST',signal,cache:'no-store',headers:{'Content-Type':'application/json','X-Session':token},body:JSON.stringify({path:scope.path,planetId:scope.planetId})})
  if(!response.ok){
    if(response.status===401||response.status===403||response.status===404||response.status===409)throw Error('当前工作区授权或行星状态已变化，请重试或返回轨道。')
    throw Error('水文保护读取失败，请重试。')
  }
  return checkedProtection(await response.json(),scope)
}
