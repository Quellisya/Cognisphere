import {useText} from './Display'
import {useEffect,useRef,useState} from 'react'
import type {NavigationSnapshot,ReviewRevivalEvent} from './V2RNavigationClient'

export function reviewRevivalDelta(prior:Set<string>|undefined,events:readonly ReviewRevivalEvent[]){
 const seen=new Set(events.map(e=>e.eventId))
 return {seen:prior?new Set([...prior,...seen]):seen,event:prior?[...events].reverse().find(e=>!prior.has(e.eventId)):undefined}
}
/** Only a new authenticated server event in an already-open actual workspace
 * may play. Cold loads never pretend that historical activity just occurred. */
export function useReviewRevival(scope:string,navigation?:NavigationSnapshot){
 const prior=useRef<{scope:string;seen?:Set<string>}>({scope}),[event,setEvent]=useState<ReviewRevivalEvent>()
 useEffect(()=>{
  if(prior.current.scope!==scope){prior.current={scope};setEvent(undefined)}
  if(!navigation){setEvent(undefined);return}
  const rows=navigation.reviewRevivalEvents??[],next=reviewRevivalDelta(prior.current.seen,rows)
  prior.current.seen=next.seen
  if(next.event)setEvent(next.event)
  else setEvent(old=>old?rows.find(row=>row.eventId===old.eventId):undefined)
 },[scope,navigation])
 useEffect(()=>{if(!event)return;const clock=window.setTimeout(()=>setEvent(undefined),12000);return()=>window.clearTimeout(clock)},[event?.eventId])
 return {event:prior.current.scope===scope&&navigation?event:undefined,dismiss:()=>setEvent(undefined)}
}
export function ReviewRevivalFeedback({event,onDismiss}:{event:ReviewRevivalEvent;onDismiss:()=>void}){
 const t=useText()
 return <section className="e6-revival-feedback v2rw-card" data-testid="e6-review-revival" data-event-id={event.eventId} role="status">
  <strong>{event.relationId?t("关系复习成功 · 回响"):t("独立复习成功 · 知识回响")}</strong>
  {event.relationId?<p>{t("本次仅恢复该关系的复习状态，不自动核验知识建筑。")}</p>:<p>{event.directKnowledgeIds.length}{" "+t("项直接知识 ·")+" "}{event.projectionPlanetIds.length}{" "+t("个实际星球映射 ·")+" "}{event.neighborKnowledgeIds.length}{" "+t("项相邻知识短暂响应。相邻响应不改变掌握、复习日期或成长阶段。")}</p>}
  <button className="v2rw-text-button" type="button" onClick={onDismiss}>{t("跳过回响")}</button>
 </section>
}
