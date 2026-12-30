import {useEffect,useState} from 'react'
import type {C3NoteLocation} from './C3ApprovalFlow'
import {C6Tasks,type C6TaskTarget} from './C6Tasks'
import {C6Conversations,C6Memories} from './C6MemoryReview'
import {C6Cleanup,C6Preference} from './C6Cleanup'
import type {C6CleanupQuery,C6Settings,C6TaskKind} from './C6MemoryClient'
import './c6-memory.css'
export type C6MemoryProps={path:string;token:string;workspaceIdentity:string;initialTab?:'tasks'|'memory'|'settings';initialTask?:C6TaskTarget;scopeId?:string;refreshRevision?:number;visible?:boolean;onOpenTask?:(kind:C6TaskKind,id:string,resume?:boolean)=>void;onOpenNote?:(noteId:string,anchor?:C3NoteLocation)=>void;onOpenConversation?:(id:string)=>void;onSettingsChanged?:(settings:C6Settings)=>void;onDismiss?:()=>void;onOpenMaintenance?:()=>void}
export function C6MemoryFlow(props:C6MemoryProps){return <C6Instance key={props.workspaceIdentity+'\0'+props.path} {...props}/>}
function C6Instance({path,token,initialTab='memory',initialTask,scopeId,refreshRevision=0,visible=true,onOpenTask,onOpenNote,onOpenConversation,onSettingsChanged,onOpenMaintenance}:C6MemoryProps){
 const [tab,setTab]=useState(initialTask?'tasks':initialTab),[memoryTab,setMemoryTab]=useState<'memory'|'conversations'|'cleanup'>('memory'),[cleanupInput,setCleanupInput]=useState<C6CleanupQuery>(),[revision,bump]=useState(0),[returnTo,setReturnTo]=useState<'memory'|'conversations'>('memory')
 useEffect(()=>{setTab(initialTask?'tasks':initialTab)},[initialTab,initialTask?.id,initialTask?.kind])
 function startCleanup(input:C6CleanupQuery={}){setCleanupInput(input);setReturnTo(memoryTab==='conversations'?'conversations':'memory');setMemoryTab('cleanup');setTab('memory')}
 const refresh=refreshRevision+revision
 return <section className="c6-flow" data-c6-memory-flow aria-label="认知核心 · 记忆与任务"><header className="c6-hero"><div><small>认知核心 · 本地管理</small><h2>记忆与任务</h2><p>定位实际历史、保存重要记忆与审阅候选，不扩大任何 AI 权限。</p></div></header><nav className="c6-tab-row" aria-label="记忆与任务管理"><button type="button" aria-pressed={tab==='tasks'} onClick={()=>setTab('tasks')}>统一任务</button><button type="button" aria-pressed={tab==='memory'} onClick={()=>setTab('memory')}>本地记忆</button><button type="button" aria-pressed={tab==='settings'} onClick={()=>setTab('settings')}>向导表达与保留</button></nav>
 {tab==='tasks'?<>{onOpenMaintenance&&<section className="c6-glass" aria-label="本地巡检记录"><h3>本地巡检</h3><p>扫描检查点、暂停与恢复记录在统一维护中心，不混入审批或语义协作任务。</p><button type="button" data-testid="v2r-d2-open-tasks" disabled={!visible} onClick={onOpenMaintenance}>查看巡检任务</button></section>}<C6Tasks path={path} token={token} initialTask={initialTask} scopeId={scopeId} refreshRevision={refresh} visible={visible} onOpenTask={onOpenTask} onOpenNote={onOpenNote}/></>:tab==='settings'?<C6Preference path={path} token={token} refreshRevision={refresh} onChanged={onSettingsChanged}/>:<><nav className="c6-tab-row c6-subtabs" aria-label="记忆分层用途"><button type="button" aria-pressed={memoryTab==='memory'} onClick={()=>setMemoryTab('memory')}>回忆与长期记忆</button><button type="button" aria-pressed={memoryTab==='conversations'} onClick={()=>setMemoryTab('conversations')}>会话历史</button><button type="button" aria-pressed={memoryTab==='cleanup'} onClick={()=>startCleanup()}>分层清理</button></nav>
 {memoryTab==='memory'?<C6Memories path={path} token={token} refreshRevision={refresh} onOpenConversation={onOpenConversation} onCleanup={startCleanup}/>:memoryTab==='conversations'?<C6Conversations path={path} token={token} refreshRevision={refresh} onOpenConversation={onOpenConversation} onCleanup={startCleanup}/>:<C6Cleanup path={path} token={token} initial={cleanupInput} onBack={()=>setMemoryTab(returnTo)} onComplete={()=>bump(n=>n+1)}/>}</>}
 </section>
}

