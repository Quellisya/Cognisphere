import type {NavigationSnapshot,NavReference} from './V2RNavigationClient'
export type ReferenceLabel={source:string;owner:string;detail:string;accessibleName:string;title:string}
const compact=(value:string,max=65)=>{
 const chars=Array.from(value.replace(/\s+/g,' ').trim())
 return chars.length<=max?chars.join(''):chars.slice(0,Math.floor(max*.65)).join('')+'…'+chars.slice(-(max-Math.floor(max*.65)-1)).join('')
}
/** A source label is based only on canonical navigation records, never inferred
 * from the titled text, local sample fixtures or the current building. */
export function referenceLabels(references:readonly NavReference[],navigation?:NavigationSnapshot):ReadonlyMap<string,ReferenceLabel>{
 const plots=new Map((navigation?.plots??[]).map(plot=>[plot.knowledgeId,plot])),planets=new Map((navigation?.planets??[]).map(p=>[p.id,p.name]))
 const rows=references.map(ref=>{
  const storedSource=typeof ref.source==='string'?ref.source:''
  const stated=storedSource.trim()
  const source=stated?storedSource:'未注明来源'
  const shortSource=stated?compact(stated):'未注明来源'
  const plot=ref.ownerKnowledgeId?plots.get(ref.ownerKnowledgeId):undefined
  const owner=plot?compact([planets.get(plot.planetId),plot.name].filter(Boolean).join(' / ')):
    ref.ownerKnowledgeId?'主归属暂不可读取':'暂无主归属'
  const detail='来源：'+shortSource+' · 主归属：'+owner
  const base='阅读引用 · '+ref.name+(ref.missing?'（失效）':'')
  return {ref,source,owner,detail,base,title:'来源：'+source+' · 主归属：'+owner}
 })
 const count=new Map<string,number>(),signatures=new Map<string,number>()
 for(const row of rows){count.set(row.base,(count.get(row.base)??0)+1);const key=row.base+'\0'+row.detail;signatures.set(key,(signatures.get(key)??0)+1)}
 return new Map(rows.map(row=>{
  const duplicate=(count.get(row.base)??0)>1,indistinguishable=(signatures.get(row.base+'\0'+row.detail)??0)>1
  const detail=row.detail+(indistinguishable?' · 笔记 ID：'+row.ref.noteId:'')
  return [row.ref.noteId,{source:row.source,owner:row.owner,detail,accessibleName:row.base+(duplicate?' · '+detail:''),title:row.title}]
 }))
}
