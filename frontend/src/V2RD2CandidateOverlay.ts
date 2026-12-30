import type {D2Suggestion} from './D2MaintenanceClient'
import type {NavigationSnapshot} from './V2RNavigationClient'
import type {NavigationEdge} from './V2RNavigationLayers'

// A patrol suggestion has no formal route. Only two distinct, still placed
// knowledge IDs can render a candidate (read-only) overlay.
export function boundMaintenanceEdges(suggestions:readonly D2Suggestion[],navigation:NavigationSnapshot):NavigationEdge[]{
 const placed=new Set(navigation.plots.filter(p=>!p.sourceMissing).map(p=>p.knowledgeId))
 return suggestions.flatMap(s=>{
  if(s.status!=='pending'||s.kind!=='cross-domain-reference'||s.endpoints.length!==2)return []
  const [a,b]=s.endpoints.map(e=>e.knowledgeId)
  if(!a||!b||a===b||!placed.has(a)||!placed.has(b))return []
  return [{id:'d2:'+s.id,status:'candidate',kind:'maintenance-candidate',node:a,target:b}]
 }).sort((a,b)=>a.id.localeCompare(b.id))
}
