import {listC5,type C5Task} from './C5Client'
import type {NavigationSnapshot} from './V2RNavigationClient'
import type {NavigationEdge} from './V2RNavigationLayers'

export type BoundCandidateEdge=NavigationEdge & {id:string;status:'candidate';taskId:string;candidateId:string;label:string}
// Use only a stable backend binding. A copied title or an unplaced candidate
// cannot produce a fake planet, knowledge object, path, or selectable endpoint.
export function boundCandidateEdges(tasks:readonly C5Task[],navigation:NavigationSnapshot):BoundCandidateEdge[]{
 const placed=new Set(navigation.plots.filter(p=>!p.sourceMissing).map(p=>p.knowledgeId))
 function resolve(binding:unknown){
  if(typeof binding!=='string'||!binding)return undefined
  const owner=navigation.references.find(r=>r.noteId===binding&&!r.missing)?.ownerKnowledgeId
  if(owner&&placed.has(owner))return owner
  const matches=[...new Set(navigation.plots.filter(p=>!p.sourceMissing&&(p.noteId===binding||p.sourceNoteId===binding)).map(p=>p.knowledgeId))]
  return matches.length===1?matches[0]:undefined
 }
 const edges:BoundCandidateEdge[]=[]
 for(const task of tasks){
  if(!['ready','partial','running'].includes(task.status))continue
  const byId=new Map(task.items.map(item=>[item.id,item]))
  for(const item of task.items){
   if(!['relation','analogy'].includes(item.kind)||!['candidate','review'].includes(item.status)||!item.sourceId||!item.targetId)continue
   const a=byId.get(item.sourceId),b=byId.get(item.targetId)
   if(!a||!b||['ignored','ambiguous','blocked'].includes(a.status)||['ignored','ambiguous','blocked'].includes(b.status))continue
   const node=resolve(a.binding),target=resolve(b.binding)
   if(!node||!target||node===target)continue
   edges.push({id:'c5:'+task.id+':'+item.id,status:'candidate',kind:item.kind==='analogy'?'类比候选':'关系候选',node,target,taskId:task.id,candidateId:item.id,label:item.title})
  }
 }
 return edges.sort((a,b)=>a.id.localeCompare(b.id))
}
export async function readCandidateTasks(path:string,token:string,signal?:AbortSignal){return listC5({path,token,signal})}
