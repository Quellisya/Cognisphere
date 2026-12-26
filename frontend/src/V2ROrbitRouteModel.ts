import {projectBodies,type SceneBody} from './V2RSceneModel'
import {isPending,type NavigationEdge,type NavigationEndpoint} from './V2RNavigationLayers'
export type OrbitPlot={knowledgeId:string;planetId:string}
export type ProjectedOrbitRoute=NavigationEdge & {id:string;edgeIds:string[];count:number;sourceLabel:string;targetLabel:string}
function admitted(edge:NavigationEdge){
 const invalid=['invalid','pending','candidate','review','revoked','ignored','dismissed','proposed','待复核','失效','待证','候选','未确认']
 return !!edge.id&&edge.node!==edge.target&&edge.kind!=='投影'&&!invalid.includes(edge.status??'')&&!invalid.includes(edge.state??'')
}
function ancestorPath(id:string,bodies:Map<string,SceneBody>){
 const result:SceneBody[]=[];const seen=new Set<string>()
 let current=bodies.get(id)
 while(current&&!seen.has(current.id)){result.unshift(current);seen.add(current.id);current=bodies.get(current.parent)}
 // A dangling parent or cycle must not masquerade as a valid projected galaxy.
 if(current||result[0]?.parent)return []
 return result
}
function projectRoutes(
 edges:readonly NavigationEdge[],plots:readonly OrbitPlot[],bodies:readonly SceneBody[],scopeId:string,visibleIds:readonly string[]|undefined,mode:'formal'|'candidate'|'pending'
){
 const byId=new Map(bodies.map(b=>[b.id,b])),plotById=new Map(plots.map(p=>[p.knowledgeId,p]))
 const knownScope=scopeId?byId.get(scopeId):undefined
 const endpoints=new Map<string,NavigationEndpoint>()
 const visible=visibleIds?new Set(visibleIds):undefined
 const local=new Map(projectBodies(bodies,scopeId).filter(x=>x.ownerId===x.id&&x.id&&(!visible||visible.has(x.id))).map(v=>[v.id,v]))
 const global=new Map(projectBodies(bodies,'').filter(v=>v.ownerId===v.id&&v.id).map(v=>[v.id,v]))
 for(const v of local.values())endpoints.set(v.id,{position:v.xyz,label:v.name,visualRadius:v.role==='galaxy'?1.65:v.role==='planet'?1.10:v.role==='moon'?.45:0})
 const scopePath=knownScope?ancestorPath(knownScope.id,byId):[]
 function bodyEndpoint(bodyId:string):string|undefined{
  const path=ancestorPath(bodyId,byId);if(!path.length)return undefined
  if(!scopeId)return local.has(path[0].id)?path[0].id:undefined
  const index=path.findIndex(x=>x.id===scopeId)
  if(index>=0){const child=path[index+1]??path[index];return local.has(child.id)?child.id:undefined}
  if(!scopePath.length)return undefined
  // A foreign body remains foreign. Place one explicit gateway per actual
  // outside branch; direction is computed from existing projection coords
  // at the first divergent parent (including nested galaxies).
  let common=0
  while(common<scopePath.length&&common<path.length&&scopePath[common].id===path[common].id)common++
  const away=path[common],origin=scopePath[common]
  if(!away||!origin)return undefined
  const parent=common?path[common-1].id:''
  const siblings=parent?new Map(projectBodies(bodies,parent).map(v=>[v.id,v])):global
  const dest=siblings.get(away.id),home=siblings.get(origin.id)
  if(!dest||!home)return undefined
  const dx=dest.xyz[0]-home.xyz[0],dy=dest.xyz[1]-home.xyz[1],dz=dest.xyz[2]-home.xyz[2]
  // The overview is XY, a galaxy is XZ; transform only the display plane
  // and preserve actual directional difference rather than generate random gates.
  const z=parent?dz:dy, len=Math.hypot(dx,z)
  if(len<1e-6)return undefined
  const id='portal:'+away.id
  if(!endpoints.has(id))endpoints.set(id,{position:[16*dx/len,2,16*z/len],portal:true,label:'通往 '+away.name,planetId:away.id})
  return id
 }
 function endpoint(knowledgeId:string):string|undefined{const plot=plotById.get(knowledgeId);return plot?bodyEndpoint(plot.planetId):undefined}
 const grouped=new Map<string,ProjectedOrbitRoute>()
 const seen=new Set<string>()
 for(const edge of edges){
  if((mode==='candidate'?(!edge.id||edge.status!=='candidate'||edge.node===edge.target):mode==='pending'?!isPending(edge):!admitted(edge))||seen.has(edge.id!))continue;seen.add(edge.id!)
  const source=endpoint(edge.node),target=endpoint(edge.target)
  if(!source||!target||source===target)continue
  // Don't show a transit solely between two external portals when this local
  // galaxy isn't an endpoint of that edge at all.
  if(scopeId&&endpoints.get(source)?.portal&&endpoints.get(target)?.portal)continue
  const key=JSON.stringify([source,target]);const row=grouped.get(key)
  if(row){row.count++;row.edgeIds.push(edge.id!)}
  else grouped.set(key,{id:edge.id!,node:source,target,kind:mode==='candidate'?'候选关系（不可导航）':mode==='pending'?'待复核关系':'正式知识航道',...(mode==='formal'?{}:{status:mode}),edgeIds:[edge.id!],count:1,
   sourceLabel:endpoints.get(source)?.label??source,targetLabel:endpoints.get(target)?.label??target})
 }
 // Representative ID is an actual admitted edge, never an invented aggregate ID.
 // Deterministic ordering stable across graph response ordering.
 const routes=[...grouped.values()].map(row=>({...row,id:[...row.edgeIds].sort()[0],edgeIds:[...row.edgeIds].sort()})).sort((a,b)=>a.node.localeCompare(b.node)||a.target.localeCompare(b.target))
 return {endpoints,edges:routes,rows:routes,routes,endpointForKnowledge:endpoint,endpointForBody:bodyEndpoint}
}
export function projectFormalRoutes(edges:readonly NavigationEdge[],plots:readonly OrbitPlot[],bodies:readonly SceneBody[],scopeId:string,visibleIds?:readonly string[]){
 return projectRoutes(edges,plots,bodies,scopeId,visibleIds,'formal')
}
export function projectCandidateRoutes(edges:readonly NavigationEdge[],plots:readonly OrbitPlot[],bodies:readonly SceneBody[],scopeId:string,visibleIds?:readonly string[]){
 return projectRoutes(edges,plots,bodies,scopeId,visibleIds,'candidate')
}
export function projectPendingRoutes(edges:readonly NavigationEdge[],plots:readonly OrbitPlot[],bodies:readonly SceneBody[],scopeId:string,visibleIds?:readonly string[]){
 return projectRoutes(edges,plots,bodies,scopeId,visibleIds,'pending')
}
/** The transfer scene composes the same canonical local chart through every
 * ancestor. No fixed sample coordinates and no assumption of one galaxy level. */
export function globalBodyPosition(bodies:readonly SceneBody[],id:string):[number,number,number]|undefined{
 const byId=new Map(bodies.map(b=>[b.id,b])),path=ancestorPath(id,byId)
 if(!path.length)return
 const result:[number,number,number]=[0,0,0]
 for(let i=0;i<path.length;i++){
  const v=projectBodies(bodies,i?path[i-1].id:'').find(b=>b.ownerId===path[i].id&&b.id===path[i].id)
  if(!v)return
  const scale=.23**i
  for(let j=0;j<3;j++)result[j]+=v.xyz[j]*scale
 }
 return result
}

