import type {D3NoteTarget} from './D3NoteRelationsPanel'
import type {D4ReclassificationTarget} from './D4ReclassificationClient'
import {useText} from './Display'
import {noteReferences,stableNoteHref} from './StableNoteLink'
import { Resources } from './Resources'
import { createPortal } from 'react-dom'
import { ReactFlow, MarkerType, Controls } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { Tasks } from './Tasks'
import { useEffect, useMemo, useRef, useState } from 'react'
import {V2RNoteReader,type ReaderNote,type ReaderReference} from './V2RNoteReader'
import {LibraryPrivacyCard,LibraryOwnership,LibraryHistory,LibraryDisclosure,LibraryMatchSnippet} from './V2RLibraryPanels'
import {readLibraryNote,searchLibrary,readerAttachments,downloadLocalAttachment,matchForReader,type LibraryDetail,type LibrarySearch,type LibraryHit} from './V2RLibraryClient'
import type {C3RelationKind} from './C3ApprovalClient'
import './v2r-notes.css'

import type { Body } from './BodyEditor'

type Link = { id: string, node: string, target: string, kind: string }
type Structure = {links: Link[], aliases: Record<string,string>, revision:number, history:{label:string}[]}
type Note = ReaderNote
const isAI=(note:Note)=>note.metadata?.kind==='ai'
const heading=(note:Note)=>(note.body.trim().split(/\r?\n/)[0]??'').replace(/^#{1,6}\s+/,'').trim()||'无标题笔记'
const normal=(value:string)=>value.normalize('NFKC').toLowerCase()
type StoredDraft={id?:string;source:string;body:string;expected_version?:string}
type Target = { noteId?:string, bodyId?:string, query?:string, create?:boolean, read?:boolean }
type GrowthView = {bodies:Body[],choose:(body:Body)=>void,notes:Note[],projected:(id:string|undefined,target:string)=>boolean}
export type C3NoteReview = ({kind:'create';node:string;target:string;relationKind:C3RelationKind;nodeTitle:string;targetTitle:string}|{kind:'remove';relationId:string}|{kind:'history'})&{noteId?:string;bodyId?:string}
import type {E3DiagnosisAction} from './E3ExamClient'
import type {VerificationTarget as ProjectVerificationTarget,CandidateTarget} from './E4ProjectPresentation'
type NotesProps = {
  workspacePath:string, locate:(body:Body)=>void, token:string, bodies:Body[],
  renderGrowth?:(view:GrowthView)=>void, choose?:(body:Body)=>void,
  related?:React.RefObject<(id:string)=>string[]>, sky?:HTMLDivElement|null,
  requested?:Target, onSaved?:()=>void, onOpenMap?:()=>void,workspaceId?:string,profileInstanceId?:string,workspaceInstanceScope?:string,onOpenExamDiagnosis?:(target:E3DiagnosisAction)=>void,onAssessmentChanged?:()=>void,onOpenProjectVerification?:(target:ProjectVerificationTarget)=>void,onOpenProjectCandidate?:(target:CandidateTarget)=>void,onReviewRelation?:(event:C3NoteReview)=>void,onOpenRelationInspect?:(target:D3NoteTarget)=>void,onOpenReclassification?:(target?:D4ReclassificationTarget)=>void
}
const blank = { source: '', body: '' }

type Learning = {
  evidence: {id:string, evidence:string, verification:{history:{passed:boolean}[]}}[]
  reviews: {id:string}[]
}

function NoteEvidence({query}:{query:string}) {
  const [data, setData] = useState<Learning | null>()
  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/v2/neighborhood?' + query, {signal:controller.signal}).then(async response => {
      if (!response.ok) throw Error()
      setData(await response.json())
    }).catch(() => {if (!controller.signal.aborted) setData(null)})
    return () => controller.abort()
  }, [query])
  if (data === null) return <p>无法读取学习证据</p>
  if (!data) return null
  const passed = data.evidence.flatMap(task => task.verification.history).filter(item => item.passed).length
  return <section>
    <h4>学习证据</h4>
    <p>通过 {passed} 次 · 复习单元 {data.reviews.length} 个</p>
    {data.evidence.map(task => <p key={task.id}>{task.evidence}</p>)}
  </section>
}

export function Notes({workspacePath, locate, token, bodies, sky, renderGrowth, choose:chooseBody, related:lookup,
  requested,onSaved,onOpenMap,workspaceId,profileInstanceId,workspaceInstanceScope,onOpenExamDiagnosis,onAssessmentChanged,onOpenProjectVerification,onOpenProjectCandidate,onReviewRelation,onOpenRelationInspect,onOpenReclassification}:NotesProps) {
  const scoped=(action:string)=>'/api/v1/'+action+(action.includes('?')?'&':'?')+'path='+encodeURIComponent(workspacePath)
  const tr=useText()
  const modern=!renderGrowth&&!chooseBody&&!sky
  const [structure, update] = useState<Structure>({links:[], aliases:{}, revision:0, history:[]})
  const {links, aliases} = structure
  const [preview, show] = useState('')
  const [records, list] = useState<Note[]>([])
  const notes = records.filter(n => !aliases[n.id!])
  const title = (id:string) => {const found=records.find(n=>n.id===id);return found?heading(found):bodies.find(g=>g.id===id)?.name??id}
  const [filter, setFilter] = useState(requested?.bodyId ?? '')
  const active = bodies.find(g => g.id === filter)

  const [view, switchTo] = useState('列表')
  const [kind,setKind]=useState<'personal'|'ai'>('personal')
  const [mode,setMode]=useState<'edit'|'read'>('edit')
  const [readingTrail,setReadingTrail]=useState<{id:string,scroll:number}[]>([])
  const readingId=readingTrail.at(-1)?.id
  const [readerDetail,setReaderDetail]=useState<LibraryDetail>()
  const [readerHit,setReaderHit]=useState<LibraryHit>()
  const [readerError,setReaderError]=useState('')
  const [readerRetry,refreshReader]=useState(0)
  const readerHeading=useRef<HTMLHeadingElement>(null)
  const readerScroll=useRef<number|undefined>(undefined)
  const readerBackFocus=useRef<string|undefined>(undefined)
  const editorBack=useRef<{trail:{id:string,scroll:number}[],scroll:number}|undefined>(undefined)
  const origin=useRef<HTMLElement|null>(null)
  const [viewPreview,setViewPreview]=useState(false)
  const [showResources,setShowResources]=useState(false)
  const [selected, select] = useState<string>()
  const [page, paginate] = useState(0)
  const dialog = useRef<HTMLDialogElement>(null)

  const [draft, edit] = useState<Note>(blank)
  const baseline=useRef<Note>(blank)
  const [recoverable,setRecoverable]=useState<StoredDraft>()
  const draftKey=(id?:string)=>'cognisphere-note-draft:v2:'+encodeURIComponent(workspaceInstanceScope??workspacePath)+':'+encodeURIComponent(id??'new')
  function cachedDraft(id?:string){try{
    const value:StoredDraft|null=JSON.parse(sessionStorage.getItem(draftKey(id))??'null')
    if(value&&value.id===id&&typeof value.body==='string'&&typeof value.source==='string')return value
  }catch{/* Browser storage can be disabled; the active editor remains usable. */}}
  function clearCache(id?:string){try{sessionStorage.removeItem(draftKey(id))}catch{}}
  function updateDraft(next:Note){
    edit(next);setRecoverable(undefined)
    try{
      if(next.body===baseline.current.body&&next.source===baseline.current.source)clearCache(next.id)
      else sessionStorage.setItem(draftKey(next.id),JSON.stringify({id:next.id,body:next.body,source:next.source,expected_version:next.expected_version}))
    }catch{report('浏览器无法保存草稿，刷新后更改可能丢失。')}
  }
  const [referenceLibrary,setReferenceLibrary]=useState<LibraryDetail>()
  const textarea=useRef<HTMLTextAreaElement>(null)
  const [referenceChoice,setReferenceChoice]=useState('')
  const [referenceTrail,setReferenceTrail]=useState<{id:string,scroll:number}[]>([])
  const activeReference=referenceTrail.at(-1)?.id
  const [reference,setReference]=useState<Note>()
  const [referenceError,setReferenceError]=useState('')
  const referenceTitle=useRef<HTMLHeadingElement>(null)
  const restoreDraft=useRef<{start:number,end:number,scroll:number,boxScroll:number}|undefined>(undefined)
  const restoreReferenceScroll=useRef<number|undefined>(undefined)
  function followReference(id:string){
    if(!id||activeReference===id||busy)return
    if(!activeReference){
      const node=textarea.current
      restoreDraft.current=node?{start:node.selectionStart,end:node.selectionEnd,scroll:node.scrollTop,boxScroll:dialog.current?.scrollTop??0}:undefined
    }
    setReference(undefined);setReferenceLibrary(undefined);setReferenceError('')
    setReferenceTrail(previous=>[...previous,{id,scroll:dialog.current?.scrollTop??0}])
  }
  function backReference(){
    const frame=referenceTrail.at(-1)
    if(!frame)return
    if(referenceTrail.length>1){restoreReferenceScroll.current=frame.scroll;setReference(undefined);setReferenceError('')}
    setReferenceTrail(previous=>previous.slice(0,-1))
  }
  useEffect(()=>{
    if(activeReference){
      const controller=new AbortController()
      const exact=Object.hasOwn(aliases,activeReference)?aliases[activeReference]:activeReference
      setReference(undefined);setReferenceLibrary(undefined);setReferenceError('')
      const read=modern?readLibraryNote(workspacePath,exact,controller.signal).then(data=>{
        if(data.resolvedId!==exact)throw Error();if(!controller.signal.aborted)setReferenceLibrary(data);return data.note
      }):fetch('/api/v2/neighborhood?'+new URLSearchParams({path:workspacePath,entityId:exact}),{signal:controller.signal,cache:'no-store'}).then(async response=>{
        if(!response.ok)throw Error();const data=await response.json();return Array.isArray(data.notes)?data.notes.find((item:Note)=>item.id===exact):undefined
      })
      read.then(record=>{if(!record||record.id!==exact)throw Error();if(!controller.signal.aborted)setReference(record)}).catch(()=>{if(!controller.signal.aborted)setReferenceError('笔记链接已失效，或目标已删除/不可访问。')})
      return()=>controller.abort()
    }
    const cursor=restoreDraft.current
    if(cursor){restoreDraft.current=undefined;requestAnimationFrame(()=>{
      textarea.current?.focus({preventScroll:true})
      textarea.current?.setSelectionRange(cursor.start,cursor.end)
      if(textarea.current)textarea.current.scrollTop=cursor.scroll
      if(dialog.current)dialog.current.scrollTop=cursor.boxScroll
    })}
  },[activeReference,workspacePath,aliases])
  useEffect(()=>{
    if(!activeReference)return
    referenceTitle.current?.focus({preventScroll:true})
    if(dialog.current)dialog.current.scrollTop=restoreReferenceScroll.current??0
    if(reference||referenceError)restoreReferenceScroll.current=undefined
  },[activeReference,reference,referenceError])
  useEffect(()=>{
    if(mode!=='read'||!readingId)return
    const controller=new AbortController(),exact=Object.hasOwn(aliases,readingId)?aliases[readingId]:readingId
    setReaderDetail(undefined);setReaderError('')
    readLibraryNote(workspacePath,exact,controller.signal).then(value=>{
      if(value.resolvedId!==exact)throw Error('目标笔记身份不一致。')
      if(!controller.signal.aborted)setReaderDetail(value)
    }).catch(e=>{if(!controller.signal.aborted)setReaderError(e instanceof Error?e.message:'笔记已失效或无法读取。')})
    return()=>controller.abort()
  },[mode,readingId,workspacePath,aliases,readerRetry])
  useEffect(()=>{if(mode==='read'&&readingId){readerHeading.current?.focus({preventScroll:true});if(dialog.current)dialog.current.scrollTop=readerScroll.current??0;if(readerDetail||readerError){readerScroll.current=undefined;if(readerBackFocus.current){const id=readerBackFocus.current;readerBackFocus.current=undefined;requestAnimationFrame(()=>Array.from(dialog.current?.querySelectorAll<HTMLElement>('[data-reader-reference],[data-reader-reference-card]')??[]).find(node=>(node.dataset.readerReference??node.dataset.readerReferenceCard)===id)?.focus({preventScroll:true}))}}}},[mode,readingId,readerDetail,readerError])
  function openReader(note:Note,from?:HTMLElement){
    if(!note.id)return
    origin.current=from??(document.activeElement instanceof HTMLElement?document.activeElement:null)
    select(note.id);setReaderHit(keyword?hitMap.get(note.id):undefined);setKind(isAI(note)?'ai':'personal');setMode('read');setReaderDetail(undefined);setReaderError('');setReadingTrail([{id:note.id,scroll:0}]);readerScroll.current=undefined
    if(dialog.current&&!dialog.current.open){if(typeof dialog.current.showModal==='function')dialog.current.showModal();else dialog.current.setAttribute('open','')}
  }
  function followReader(id:string){if(!id||id===readingId)return;setReadingTrail(old=>[...old,{id,scroll:dialog.current?.scrollTop??0}]);setReaderDetail(undefined);setReaderError('')}
  function closeReader(){const frame=readingTrail.at(-1);if(readingTrail.length>1&&frame){readerScroll.current=frame.scroll;readerBackFocus.current=frame.id;setReadingTrail(old=>old.slice(0,-1));setReaderDetail(undefined)}else dialog.current?.close()}
  const projection = links.find(link => link.node === draft.id && link.kind === '投影' && link.target === filter)
  const evidenceQuery = new URLSearchParams({path:workspacePath, entityId:draft.id ?? ''})
  if (projection) evidenceQuery.set('projectionId',projection.id)
  const [status, report] = useState('')
  const [disk, compare] = useState<Note>()
  const [busy, saving] = useState(false)
  const [loaded,setLoaded]=useState(false)
  useEffect(() => {
    const controller=new AbortController()
    const read=(action:string)=>fetch(scoped(action),{signal:controller.signal}).then(async response=>{
      if(!response.ok) throw Error()
      return response.json()
    })
    Promise.all([read('structure'),read('notes')]).then(([nextStructure,nextRecords])=>{
      if(controller.signal.aborted)return
      update(nextStructure)
      list(nextRecords)
      setLoaded(true)
    }).catch(()=>{if(!controller.signal.aborted)report('无法读取笔记，请检查当前工作区。')})
    return()=>controller.abort()
  }, [workspacePath])

  const requestedOpened=useRef(false)
  useEffect(()=>{
    if(!loaded || !requested || requestedOpened.current || (!requested.create && !requested.noteId)) return
    requestedOpened.current=true
    const target:Note|undefined=requested.create?blank:records.find(item=>item.id===(aliases[requested.noteId!] ?? requested.noteId))
    if(target){if(modern&&requested.read&&target.id)openReader(target);else open(target)}
    else report('无法找到请求的笔记。')
  },[loaded,requested,records,aliases])


  async function conflict(response: Response) {
    if (response.status !== 409) return false
    const {detail} = await response.json()
    report('无法提交，结构已变化，请刷新。' + (detail?.changes?.join('、') ?? ''))
    return true
  }

  async function change(target: string, kind: string, remove = false) {
    if(kind!=='投影'){
      if(!onReviewRelation){report('无法直接修改正式关系。请在知识工作台打开关系与变更审批。');return}
      if(!draft.id||!target||target===draft.id||!['依赖','应用','对比'].includes(kind)){report('无法建立关系，请选择两篇不同的已有笔记。');return}
      const from={noteId:draft.id,bodyId:filter||undefined}
      if(remove){
        const found=links.find(link=>link.node===draft.id&&link.target===target&&link.kind===kind)
        if(!found){report('无法定位该正式关系，请刷新。');return}
        dialog.current?.close();onReviewRelation({kind:'remove',relationId:found.id,...from});return
      }
      const event:C3NoteReview={kind:'create',node:draft.id,target,relationKind:kind as C3RelationKind,nodeTitle:title(draft.id),targetTitle:title(target),...from}
      dialog.current?.close();onReviewRelation(event);return
    }
    saving(true)
    try {
      const response = await fetch(scoped('links?remove=' + remove), {
        method: 'PUT', body: JSON.stringify({node:draft.id, target, kind}),
        headers: {'Content-Type':'application/json', 'X-Session':token,'X-Revision':String(structure.revision)}
      })
      if (await conflict(response)) return
      if (!response.ok) throw Error()
      update(await response.json())
      report('关联已更新')
      onSaved?.()
    } catch {
      report('无法更新关联，请刷新重试')
    } finally {
      saving(false)
    }
  }

  const projected = (node: string | undefined, target: string) =>
    links.some(link => link.node === node && link.kind === '投影' && link.target === target)
  const [query, search] = useState(requested?.query ?? '')
  const [natural, enable] = useState(false)
  const [concepts, index] = useState<string[][] | null>([])
  useEffect(() => {
    if (!natural) return
    fetch('/concepts.json').then(r => r.json()).then(data => {
      if (!Array.isArray(data) || !data.every(group => Array.isArray(group) &&
        group.every(word => typeof word === 'string' && word.trim()))) throw Error()
      index(data)
    }).catch(() => index(null))
  }, [natural])
  const keyword = normal(query.trim())
  const [searchData,setSearchData]=useState<LibrarySearch>(),[searchFailed,setSearchFailed]=useState(false),[searchBusy,setSearchBusy]=useState(false)
  const searchAbort=useRef<AbortController|undefined>(undefined)
  useEffect(()=>{
    searchAbort.current?.abort();setSearchData(undefined);setSearchFailed(false);setSearchBusy(false)
    if(!modern||!keyword||natural)return
    const controller=new AbortController();searchAbort.current=controller;setSearchBusy(true)
    const timeout=window.setTimeout(()=>void searchLibrary(workspacePath,query.trim(),filter||undefined,controller.signal,token).then(data=>{if(!controller.signal.aborted)setSearchData(data)}).catch(()=>{if(!controller.signal.aborted)setSearchFailed(true)}).finally(()=>{if(!controller.signal.aborted)setSearchBusy(false)}),140)
    return()=>{window.clearTimeout(timeout);controller.abort()}
  },[modern,workspacePath,keyword,filter,token,natural])
  async function moreSearch(){if(!searchData||searchBusy||!searchData.omitted)return;const controller=new AbortController();searchAbort.current?.abort();searchAbort.current=controller;setSearchBusy(true);try{
    const next=await searchLibrary(workspacePath,query.trim(),filter||undefined,controller.signal,token,'all',searchData.results.length)
    if(!controller.signal.aborted)setSearchData(old=>old?{results:[...old.results,...next.results],omitted:next.omitted}:next)
  }catch{if(!controller.signal.aborted)setSearchFailed(true)}finally{if(!controller.signal.aborted)setSearchBusy(false)}}
  const hitMap=useMemo(()=>new Map((searchData?.results??[]).map(hit=>[hit.noteId,hit])),[searchData])
  const hitOrder=useMemo(()=>new Map((searchData?.results??[]).map((hit,i)=>[hit.noteId,i])),[searchData])
  const [state, setState] = useState('')
  const [relation, setRelation] = useState('')
  useEffect(() => {
    if(renderGrowth && chooseBody) renderGrowth({bodies,choose:chooseBody,notes,projected})
    if(lookup) lookup.current = id => notes.filter(n => projected(n.id,id)).map(n => title(n.id!))
  }, [records, structure, lookup, bodies, renderGrowth, chooseBody])
  const hasProjection = (note: Note) => bodies.some(g => projected(note.id, g.id))
  const terms = natural ? (concepts ?? []).filter(group =>
    group.some(term => keyword.includes(term))).flat() : []
  const direct = new Set<string>()
  if (keyword) {
    for (const note of records) {
      const text = normal(note.body+'\n'+note.source+'\n'+note.id+'\n'+(typeof note.metadata?.candidateTopic==='string'?note.metadata.candidateTopic:''))
      const fuzzy = natural && concepts && keyword.length > 3 &&
        [...keyword].some((_, i) => i + 3 <= keyword.length && text.includes(keyword.slice(i, i + 3)))
      if (text.includes(keyword) || terms.some(term => text.includes(term)) || fuzzy)
        direct.add(aliases[note.id!] ?? note.id!)
    }
  }
  const related = new Set<string>()
  if (natural && keyword) {
    for (const {node, target} of links) {
      if (direct.has(node)) related.add(target)
      if (direct.has(target)) related.add(node)
    }
  }
  const matching = notes.filter(note => (!active || modern&&searchData&&!natural&&hitMap.has(note.id!) || projected(note.id, active.id))
    && (!state || hasProjection(note) === (state === '已投影'))
    && (!relation || links.some(link => link.kind === relation &&
      (link.node === note.id || link.target === note.id)))
    && (!keyword || (modern&&searchData&&!natural?hitMap.has(note.id!)||direct.has(note.id!):direct.has(note.id!) || related.has(note.id!))))
    .sort((a,b) => modern&&searchData&&!natural?(hitOrder.get(a.id??'')??Number.MAX_SAFE_INTEGER)-(hitOrder.get(b.id??'')??Number.MAX_SAFE_INTEGER):Number(direct.has(b.id!)) - Number(direct.has(a.id!)))
  const visible=modern?matching.filter(note=>isAI(note)===(kind==='ai')):matching
  const matches = keyword && !state && !relation ? bodies.filter(item =>
    (!active || item.parent === active.id || item.id === active.id)
    && item.name.toLowerCase().includes(keyword)) : []
  const options = bodies.map(g => <option key={g.id} value={g.id}>{g.name}</option>)

  async function commit(action: "merge" | "undo") {
    saving(true)
    try {
      const response = await fetch(scoped(action), {
        method:'POST', body:JSON.stringify({node:draft.id,target:preview}),
        headers:{'Content-Type':'application/json','X-Session':token,'X-Revision':String(structure.revision)}
      })
      if (await conflict(response)) return
      if (!response.ok) throw Error()
      update(await response.json())
      dialog.current?.close()
      onSaved?.()
    } catch {
      report('无法变更结构，请刷新重试')
    } finally {
      saving(false)
    }
  }

  function open(note: Note,from?:HTMLElement) {
    if(!dialog.current?.open)editorBack.current=undefined
    if(from)origin.current=from;else if(!dialog.current?.open)origin.current=document.activeElement instanceof HTMLElement?document.activeElement:null
    setMode('edit');setReadingTrail([]);setReaderDetail(undefined);setKind(isAI(note)?'ai':'personal');setViewPreview(false);setShowResources(false)
    baseline.current=note;setRecoverable(modern?cachedDraft(note.id):undefined)
    show('')
    compare(undefined)
    select(note.id)
    setReferenceTrail([]);setReferenceChoice('');restoreDraft.current=undefined
    edit(note)
    report('')
    if(dialog.current&&!dialog.current.open){if(typeof dialog.current.showModal==='function')dialog.current.showModal();else dialog.current.setAttribute('open','')}
  }

  function editReader(note:Note){editorBack.current={trail:[...readingTrail],scroll:dialog.current?.scrollTop??0};open(note)}
  function closeEditor(){const frame=editorBack.current;if(frame){editorBack.current=undefined;readerScroll.current=frame.scroll;setMode('read');setReadingTrail(frame.trail);setReaderDetail(undefined);setReaderError('');setReferenceTrail([])}else dialog.current?.close()}
  const saveKey=useRef<{signature:string,id:string}|undefined>(undefined)
  async function save() {
    saving(true)
    const signature=JSON.stringify({id:draft.id,expected_version:draft.expected_version,source:draft.source,body:draft.body});if(saveKey.current?.signature!==signature)saveKey.current={signature,id:crypto.randomUUID()}
    try {
      const response = await fetch(scoped('capture'), {
        method: 'POST', body: signature,
        headers: {'Content-Type':'application/json', 'X-Session':token, 'Idempotency-Key':saveKey.current.id,'X-Revision':String(structure.revision)}
      })
      if (response.status === 409) {
        const {current, changes} = (await response.json()).detail
        if (changes) {
          report('结构已变化，草稿尚未保存。' + changes.join('、'))
          return
        }
        if (current) {
          compare(current)
          return
        }
      }
      if (!response.ok) throw Error()
      compare(undefined)
      const saved: Note = await response.json()
      clearCache(draft.id);clearCache(saved.id);saveKey.current=undefined;baseline.current=saved;setRecoverable(undefined)
      list([saved, ...records.filter(n => n.id !== saved.id)])
      select(saved.id)
      paginate(0)
      edit(saved)
      report('已保存')
      onSaved?.()
    } catch {
      report('无法保存，请检查笔记文件')
    } finally {
      saving(false)
    }
  }

  const [destination, choose] = useState('')
  const [batch, reveal] = useState(false)
  const galaxy = bodies.find(g => g.id === destination)
  const [sort, order] = useState('默认顺序')
  if (sort !== '默认顺序') {
    visible.sort((a,b) => title(a.id!).localeCompare(title(b.id!), 'zh-CN'))
    if (sort === '标题降序') visible.reverse()
  }
  useEffect(() => paginate(0), [query, relation, state, filter,kind])
  const start = Math.min(page, Math.max(0, Math.ceil(visible.length/30)-1)) * 30
  const local = visible.slice(start, start + 30)
  const button = (note: Note) => <button key={note.id} type="button" aria-pressed={selected === note.id} data-note-id={note.id} data-note-kind={isAI(note)?'ai':'personal'}
    className="v2r-note-result" onClick={e=>modern?openReader(note,e.currentTarget):open(note,e.currentTarget)}>
      <strong>{heading(note).slice(0,120)}</strong>{modern?<small>{note.source||'未注明来源'}{hitMap.get(note.id??'')?.strict?' · 严格本地':''}</small>:
      natural&&keyword?<small>{direct.has(note.id!)?'匹配':'关联'} · {note.source||'本地笔记'}</small>:null}
      {modern&&view==='列表'&&keyword&&hitMap.has(note.id??'')&&<LibraryMatchSnippet hit={hitMap.get(note.id??'')!}/>}
  </button>
  function referencesFor(note:Note):ReaderReference[]{
    const out=new Map<string,ReaderReference>(noteReferences(note.body,workspaceId).map(item=>[item.noteId,{...item,missing:!records.some(n=>n.id===(aliases[item.noteId]??item.noteId))}]))
    for(const link of links){if(link.kind==='投影')continue;const id=link.node===note.id?link.target:link.target===note.id?link.node:undefined;if(id&&!out.has(id))out.set(id,{noteId:id,title:title(id),missing:!records.some(n=>n.id===(aliases[id]??id))})}
    if(note.id)out.delete(note.id);return [...out.values()]
  }

  const tree = view === '知识树'
  const ids = new Set(local.map(n => n.id))
  const relations = tree ? local.flatMap(note => {
    const parents = bodies.filter(g => (!active || active === g) && projected(note.id, g.id))
    return (parents.length ? parents.map(g => g.id) : ['未归属']).map(source =>
      ({source, target: note.id!, label:'投影'}))
  }) : links.filter(l => l.kind !== '投影' && ids.has(l.node) && ids.has(l.target))
    .map(l => ({source:l.node, target:l.target, label:l.kind}))
  const roots = tree ? Array.from(new Set(relations.map(r => r.source))) : []
  const nodes = [
    ...roots.map((id, i) => ({id, type:'input', data:{label:bodies.find(g => g.id === id)?.name ?? id},
      position:{x:i*190, y:0}})),
    ...local.map((note,i) => ({id:note.id!, type:tree ? 'output' : 'default',
      data:{label:button(note)}, position:{x:(i%5)*190, y:160*(1+Math.floor(i/5))}}))
  ]
  return <section className={modern?'v2r-notes-library':'v2r-notes-legacy'} data-v2r-notes={modern?'':undefined} data-selected-note-id={selected??''} data-note-view={view} data-note-category={kind}>
    <header className="v2r-notes-head"><div><p className="v2r-notes-kicker">KNOWLEDGE LIBRARY</p><h3>{modern?'笔记档案':tr('列表与笔记')}</h3><p>{notes.length ? notes.length + tr(' 条笔记') : tr('尚无知识节点')}</p></div>
      <button type="button" className="cg-primary" disabled={!loaded} onClick={e=>open(blank,e.currentTarget)}>{tr("捕获想法")}</button></header>
    <div className="v2r-notes-search"><label className="v2r-notes-visually-hidden" htmlFor="v2r-notes-query">{tr('搜索知识')}</label>
      <input id="v2r-notes-query" type="search" aria-label={tr("搜索知识")} placeholder="关键词、笔记来源或别名" value={query} onChange={e=>search(e.target.value)}/>
      {(query||state||relation||active)&&<button type="button" onClick={()=>{search('');setState('');setRelation('');setFilter('')}}>{tr('清除筛选')}</button>}
    </div>
    {modern&&<div className="v2r-note-categories" role="group" aria-label="笔记类型">
      <button type="button" aria-pressed={kind==='personal'} onClick={()=>setKind('personal')}>个人笔记 <span>{matching.filter(note=>!isAI(note)).length}</span></button>
      <button type="button" aria-pressed={kind==='ai'} onClick={()=>setKind('ai')}>AI 笔记 <span>{matching.filter(isAI).length}</span></button>
    </div>}
    <details className="v2r-library-disclosure v2r-notes-filters" open={!modern?true:undefined}><summary>筛选与检索</summary>
      <label><input type="checkbox" checked={natural} onChange={e => enable(e.target.checked)}/>{tr("自然语言检索")}</label>
      {natural && !concepts && <p>{tr("概念索引不可用，仍可关键词检索")}</p>}
      {!!bodies.length && <label>{tr('按星系筛选')}<select aria-label={tr("按星系筛选")} value={active?.id ?? ''} onChange={e=>{paginate(0);setFilter(e.target.value)}}>
        <option value="">{tr("全部星系")}</option>{options}</select></label>}
      <label>{tr('整理状态')}<select aria-label={tr("整理状态")} value={state} onChange={e=>setState(e.target.value)}>
        <option value="">{tr("全部状态")}</option><option value="已投影">{tr("已投影")}</option><option value="未投影">{tr("未投影")}</option></select></label>
      <label>{tr('按关系筛选')}<select aria-label={tr("按关系筛选")} value={relation} onChange={e=>setRelation(e.target.value)}>
        <option value="">{tr("全部关系")}</option><option value="依赖">{tr("依赖")}</option><option value="应用">{tr("应用")}</option><option value="对比">{tr("对比")}</option></select></label>
      <label>{tr('列表排序')}<select aria-label={tr("列表排序")} value={sort} onChange={e=>{order(e.target.value);paginate(0)}}>
        <option value="默认顺序">{tr("默认顺序")}</option><option value="标题升序">{tr("标题升序")}</option><option value="标题降序">{tr("标题降序")}</option></select></label>
    </details>
    {searchBusy&&<p role="status" className="v2r-library-caption">正在检索实际本地资料…</p>}
    {searchFailed&&<p className="v2r-library-caption">索引暂不可用；以下是当前工作区实际本地笔记的关键词匹配。</p>}
    {searchData&&searchData.omitted>0&&<p className="v2r-library-caption">另有 {searchData.omitted} 条索引结果。<button type="button" disabled={searchBusy} onClick={()=>void moreSearch()}>加载更多检索结果</button></p>}
    {(query||state||relation||active)&&!visible.length&&!matches.length&&<p>{tr("没有匹配结果")}</p>}
    {matches.map(item=><button data-locate key={item.id} onClick={()=>locate(item)}>{tr("定位 ·")} {item.name}</button>)}
    <nav aria-label={tr("知识视图")} className="v2r-note-views">
      {(modern?['列表','知识树','关系网络']:['星图','知识树','关系网络','列表']).map(name=><button type="button" key={name} aria-pressed={view===name} onClick={()=>{
        if(name==='星图'&&onOpenMap)return onOpenMap();if(name==='星图')sky?.dispatchEvent(new Event('overview',{bubbles:true}));switchTo(name)
      }}>{tr(name)}</button>)}
    </nav>
    {modern&&selected&&<p className="v2r-note-selection" data-selected-id={selected}>已选 · {title(selected)}{!visible.some(item=>item.id===selected)?' · 当前筛选外':''} {records.some(item=>item.id===selected)&&<button type="button" onClick={()=>openReader(records.find(item=>item.id===selected)!)}>阅读所选</button>}</p>}
    {visible.length > 30 && <div>
      <button disabled={!page} onClick={() => paginate(page-1)}>{tr("上一页")}</button>
      {start+1}–{start+local.length} / {visible.length}
      <button disabled={start+30 >= visible.length} onClick={() => paginate(page+1)}>{tr("下一页")}</button>
    </div>}
    {view === '列表' && <>
      {!!local.length&&!!bodies.length&&<LibraryDisclosure label="本页整理" defaultOpen={!modern}>
        <label>{tr('批量投影目标')}<select aria-label={tr("批量投影目标")} value={destination} onChange={e=>{choose(e.target.value);reveal(false)}}><option value="">{tr("选择目标星系")}</option>{options}</select></label>
        <button type="button" disabled={!galaxy} onClick={()=>reveal(!batch)}>{tr(batch?'关闭预览':'预览本页投影')}</button>
        {batch&&galaxy&&<details open><summary>{tr("本页 →")} {galaxy.name}{tr("（仅预览，未写入）")}</summary><ul>{local.map(n=><li key={n.id}>{title(n.id!)} · {tr(projected(n.id,destination)?'已有投影':'新增投影')}</li>)}</ul></details>}
      </LibraryDisclosure>}
      <div role="group" aria-label={tr("笔记列表")}>{local.map(button)}</div>
    </>}
    {view === '星图' && sky && createPortal(local.map((note,i) => {
      const angle = i * 2*Math.PI / Math.min(local.length, 15)
      const radius = i < 15 ? 33 : 49
      return <div className="note-star" key={note.id}
        style={{left:50+radius*Math.cos(angle)+'%',top:50+radius*Math.sin(angle)+'%'}}>
        {button(note)}
      </div>
    }), sky)}
    {(tree || view === '关系网络') && !!local.length && <div className="note-network">
      <ReactFlow key={view+start+filter} nodes={nodes} fitView minZoom={0.1}
        nodesConnectable={false} nodesDraggable={false} elementsSelectable={false}
        edges={relations.map((edge,i) => ({...edge,id:String(i),markerEnd:{type:MarkerType.ArrowClosed}}))}>
        <Controls showInteractive={false}/>
      </ReactFlow>
    </div>}
    {modern?<LibraryDisclosure label="学习核验与试卷"><Tasks workspacePath={workspacePath} bodies={bodies} token={token} logs={notes.filter(note=>!isAI(note))} modernEvaluation workspaceId={workspaceId} profileInstanceId={profileInstanceId} onOpenDiagnosis={onOpenExamDiagnosis} onChanged={onAssessmentChanged} onOpenProjectVerification={onOpenProjectVerification} onOpenProjectCandidate={onOpenProjectCandidate}/></LibraryDisclosure>:<Tasks workspacePath={workspacePath} bodies={bodies} token={token} logs={notes}/>}
    {modern&&onOpenMap&&<button type="button" className="v2r-note-secondary" onClick={onOpenMap}>查看三维星图</button>}
    {!!structure.history.length && <details>
      <summary>{tr("变更历史")}</summary>
      {structure.history[0]?.label.startsWith('C3 · ')?<button disabled={busy||!onReviewRelation} onClick={()=>onReviewRelation?.({kind:'history',noteId:selected,bodyId:filter||undefined})}>查看审批变更与撤销</button>
        :<button disabled={busy} onClick={() => commit('undo')}>{tr("撤销上次变更")}</button>}
      <ol reversed>{structure.history.map((item,i) => <li key={structure.revision-i}>{item.label}</li>)}</ol>
    </details>}
    {status.startsWith('无法') && <p role="alert">{status}</p>}
    <dialog ref={dialog} className="notes v2r-note-dialog" aria-label={mode==='read'?'笔记阅读':'笔记编辑'} data-v2r-note-dialog data-note-mode={mode}
      onCancel={e=>{if(busy){e.preventDefault();return}if(activeReference){e.preventDefault();backReference()}else if(mode==='read'&&readingTrail.length>1){e.preventDefault();closeReader()}else if(mode==='edit'&&editorBack.current){e.preventDefault();closeEditor()}}}
      onClose={()=>{edit(blank);setReferenceTrail([]);setReadingTrail([]);setReaderDetail(undefined);setReaderHit(undefined);restoreDraft.current=undefined;editorBack.current=undefined;requestAnimationFrame(()=>{if(origin.current?.isConnected)origin.current.focus({preventScroll:true})})}}>
      {mode==='read'&&<article className="v2r-note-focus" data-v2r-focused-reader data-entity-id={readingId}>
        <div className="v2r-note-dialog-bar"><button type="button" onClick={closeReader}>{readingTrail.length>1?'返回上一笔记':'返回笔记列表'}</button>
          {readerDetail&&onOpenRelationInspect&&<button type="button" data-testid="v2r-d3-open-library-note" onClick={()=>{const note=readerDetail.note;dialog.current?.close();onOpenRelationInspect({noteId:note.id,expectedVersion:note.expected_version})}}>关系辨析</button>}
          {readerDetail&&onOpenReclassification&&<button type="button" data-testid="v2r-d4-open-library-note" onClick={()=>{const id=readerDetail.resolvedId;dialog.current?.close();onOpenReclassification({noteId:id})}}>重新归类与迁移</button>}
          {readerDetail&&<button type="button" className="cg-primary" onClick={()=>editReader(readerDetail.note)}>编辑笔记</button>}</div>
        <h2 tabIndex={-1} ref={readerHeading}>{readerDetail?heading(readerDetail.note):'阅读笔记'}</h2>
        {readerDetail?<>
          <V2RNoteReader key={readerDetail.resolvedId} note={readerDetail.note} workspaceId={workspaceId} hideTitle match={matchForReader(readerHit,readerDetail.note)} references={referencesFor(readerDetail.note)} onReference={followReader} attachments={readerAttachments(workspacePath,readerDetail)} onAttachment={downloadLocalAttachment}/>
          {stableNoteHref(workspaceId,readerDetail.resolvedId)&&<p><a data-stable-note-link href={stableNoteHref(workspaceId,readerDetail.resolvedId)} target="_blank" rel="noopener">稳定笔记链接</a></p>}
          <LibraryPrivacyCard detail={readerDetail}/><LibraryOwnership detail={readerDetail}/>
          <LibraryHistory path={workspacePath} token={token} detail={readerDetail} onRestored={saved=>{list(old=>[saved,...old.filter(n=>n.id!==saved.id)]);refreshReader(n=>n+1);onSaved?.()}}/>
        </>:<p role={readerError?'alert':'status'}>{readerError||'正在读取原文…'}{readerError&&<button type="button" onClick={()=>refreshReader(n=>n+1)}>重试读取</button>}</p>}
      </article>}
      {mode==='edit'&&activeReference&&<section data-testid="v2r-draft-reference" aria-label="参考笔记">
        <button type="button" onClick={backReference}>{referenceTrail.length>1?'返回上一笔记':'返回草稿'}</button>
        <h3 tabIndex={-1} ref={referenceTitle}>{reference?reference.body.trim().split('\n')[0]||'参考笔记':'参考笔记'}</h3>
        {reference?<><V2RNoteReader key={reference.id} note={reference} workspaceId={workspaceId} hideTitle references={referencesFor(reference).filter(item=>item.noteId!==activeReference)} onReference={followReference} attachments={readerAttachments(workspacePath,referenceLibrary)} onAttachment={downloadLocalAttachment}/>{modern&&<LibraryPrivacyCard detail={referenceLibrary}/>}
          {stableNoteHref(workspaceId,reference.id)&&<a data-stable-note-link href={stableNoteHref(workspaceId,reference.id)} target="_blank" rel="noopener">稳定笔记链接</a>}
        </>:<p role={referenceError?'alert':'status'}>{referenceError||'正在读取…'}</p>}
      </section>}
      {mode==='edit'&&<div hidden={!!activeReference} className="v2r-note-editor" data-v2r-note-editor data-note-id={draft.id??''} data-note-kind={isAI(draft)?'ai':'personal'}>
      <div className="v2r-note-dialog-bar"><div><h2>{draft.id?'编辑笔记':'新建个人笔记'}</h2><p>{isAI(draft)?'独立 AI 笔记':'个人 Markdown 原文'} · 未保存更改保留在本机草稿中。</p></div>
        {modern&&<button type="button" aria-pressed={viewPreview} onClick={()=>setViewPreview(value=>!value)}>{viewPreview?'关闭预览':'实时预览'}</button>}
      </div>
      {recoverable&&<section className="v2r-draft-recovery" data-v2r-recoverable-draft><strong>发现未保存的本机草稿</strong><p>恢复不会写入原笔记。如果原版本已改变，保存时将要求确认差异。</p>
        <button type="button" onClick={()=>updateDraft({...draft,body:recoverable.body,source:recoverable.source,expected_version:recoverable.expected_version})}>恢复草稿</button>
        <button type="button" onClick={()=>{clearCache(draft.id);setRecoverable(undefined)}}>舍弃草稿</button>
      </section>}
      <form onSubmit={e => { e.preventDefault(); save() }} onChange={() => {show(''); report('')}}>
        <label>{tr("Markdown 原文")}<textarea ref={textarea} rows={8} required disabled={busy} value={draft.body}
          onChange={e => updateDraft({...draft, body:e.target.value})}/></label>
        <label>{tr("来源")}<input disabled={busy} value={draft.source}
          onChange={e => updateDraft({...draft, source:e.target.value})}/></label>
        {modern&&viewPreview&&<div className="v2r-note-live-preview" data-v2r-live-preview><V2RNoteReader note={draft} workspaceId={workspaceId} hideMetadata/></div>}
        {disk && <div role="alert">
          {tr("文件已被外部修改，草稿尚未保存。磁盘版本如下")}
          <pre style={{whiteSpace:"pre-wrap"}}>{disk.body}</pre>
          {tr("来源 ·")} {disk.source}
          <div><button type="button" onClick={() => {
            updateDraft({...draft, expected_version: disk.expected_version})
            compare(undefined)
            report("已确认差异，再次保存将替换磁盘版本")
          }}>{tr("保留草稿并确认差异")}</button>
          <button type="button" onClick={() => {baseline.current=disk;clearCache(draft.id);edit(disk); compare(undefined)}}>{tr("采用磁盘版本")}</button></div>
        </div>}
        <p role="status">{status}</p>
        <button disabled={busy || !draft.body.trim()}>{tr("保存笔记")}</button>
        <button disabled={busy} type="button" onClick={closeEditor}>{tr("关闭")}</button>
      </form>
      {stableNoteHref(workspaceId,draft.id)&&<p><a data-stable-note-link href={stableNoteHref(workspaceId,draft.id)} target="_blank" rel="noopener">稳定笔记链接</a></p>}
      {notes.some(item=>item.id!==draft.id)&&<div>
        <label>查阅已有笔记<select value={referenceChoice} disabled={busy} onChange={e=>setReferenceChoice(e.target.value)}>
          <option value="">选择笔记</option>{notes.filter(item=>item.id!==draft.id).map(item=><option key={item.id} value={item.id}>{title(item.id!)}</option>)}
        </select></label>
        <button type="button" disabled={busy||!referenceChoice} onClick={()=>followReference(referenceChoice)}>打开参考笔记</button>
      </div>}
      {noteReferences(draft.body,workspaceId).filter(item=>item.noteId!==draft.id).map(item=><button type="button" key={item.noteId} disabled={busy}
        onClick={()=>followReference(item.noteId)}>阅读链接 · {item.title}</button>)}
      {draft.id&&<LibraryDisclosure label="学习证据" defaultOpen={!modern}><NoteEvidence key={evidenceQuery.toString()} query={evidenceQuery.toString()}/></LibraryDisclosure>}
      {draft.id&&(modern?<details className="v2r-library-disclosure" onToggle={e=>setShowResources(e.currentTarget.open)}><summary>资料与附件</summary>{showResources&&<Resources key={draft.id} node={draft.id} token={token} context={draft.body} workspacePath={workspacePath}/>}</details>:<Resources key={draft.id} node={draft.id} token={token} context={draft.body} workspacePath={workspacePath}/>)}
      {records.filter(n => draft.id && aliases[n.id!] === draft.id).map(n =>
        <details key={n.id}><summary>{tr("合并来源 ·")} {n.source || title(n.id!)}</summary><pre>{n.body}</pre></details>)}
      {draft.id&&!!bodies.length&&<LibraryDisclosure label="笔记投影" defaultOpen={!modern}><form onSubmit={e => {
        e.preventDefault()
        change(String(new FormData(e.currentTarget).get('galaxy')), '投影')
      }}>
        <label>{tr("投影至")}<select name="galaxy">{options}</select></label>
        <button disabled={busy}>{tr("添加投影")}</button>
        {bodies.filter(g => projected(draft.id, g.id)).map(g =>
          <button key={g.id} type="button" disabled={busy}
            onClick={() => change(g.id, '投影', true)}>{tr("移除投影 ·")} {g.name}</button>)}
      </form></LibraryDisclosure>}
      {draft.id&&notes.length>1&&<LibraryDisclosure label="联系与合并" defaultOpen={!modern}><form onSubmit={e => {
        e.preventDefault()
        const data = new FormData(e.currentTarget)
        change(String(data.get('target')), String(data.get('kind')))
      }}>
        <label>{tr("联系类型")}<select name="kind">
          <option value="依赖">{tr("依赖")}</option><option value="应用">{tr("应用")}</option><option value="对比">{tr("对比")}</option>
        </select></label>
        <label>{tr("目标笔记")}<select name="target" onChange={() => show('')}>
          {notes.filter(n => n.id !== draft.id).map(n =>
            <option key={n.id} value={n.id}>{heading(n)}{modern?' · '+(n.source||'未注明来源'):''}</option>)}
        </select></label>
        <button disabled={busy}>{modern?'预览建立联系':tr("建立联系")}</button>
        {modern&&onOpenReclassification&&<button type="button" disabled={busy||!draft.id||draft.body!==baseline.current.body||draft.source!==baseline.current.source} onClick={()=>{const id=draft.id;dialog.current?.close();onOpenReclassification({noteId:id})}}>预览归属拆合与迁移</button>}
        {!modern&&<button type="button" disabled={busy || records.find(n => n.id === draft.id) !== draft}
          onClick={e => {const target=String(new FormData(e.currentTarget.form!).get('target'));const record=notes.find(item=>item.id===target);if(record&&isAI(record)!==isAI(draft)){report('个人笔记与 AI 笔记不能合并，请使用独立引用。');return}show(target)}}>{tr("预览合并")}</button>}
        {!modern&&preview && <section>
          <p>{tr("将")} {title(draft.id)} {tr("合并至")} {title(preview)}{tr("，保留原文与来源，去除重复联系和自引用。")}</p>
          {links.filter(l => l.node === draft.id || l.target === draft.id).map(l =>
            <div key={l.id}>{title(l.node === draft.id ? preview : l.node)} → {l.kind} → {title(l.target === draft.id ? preview : l.target)}</div>)}
          <button type="button" disabled={busy} onClick={() => commit('merge')}>{tr("确认合并")}</button>
          <button type="button" onClick={() => show('')}>{tr("取消合并")}</button>
        </section>}
        {links.filter(link => link.node === draft.id && link.kind !== '投影').map(link =>
          <div key={link.id}>
            <span>{tr(link.kind)} · {notes.find(n => n.id === link.target)?.body.trim().split('\n')[0] ?? '笔记缺失'}</span>
            <button type="button" disabled={busy} onClick={()=>followReference(link.target)}>阅读关联笔记</button>
            <button type="button" disabled={busy} onClick={() => change(link.target, link.kind, true)}>{modern?'审查移除联系':tr("移除联系")}</button>
          </div>)}
      </form></LibraryDisclosure>}
      </div>}
    </dialog>
  </section>
}
