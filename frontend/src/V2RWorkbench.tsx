import {R08ProofPicker} from './R08ProofPicker'
import {F2TitleLookup} from './F2TitleLookup'
import {canonicalKnownId, F2KnownNote} from './F2KnownNote'
const F2CompactHome=lazy(()=>import('./F2CompactHome').then(m=>({default:m.F2CompactHome})))
import type {E1AssessmentTarget} from './E1GoalPanel'
import type {D3NoteTarget} from './D3NoteRelationsPanel'
import type {D4ReclassificationTarget} from './D4ReclassificationClient'
import type {D2MaintenanceTarget} from './D2MaintenanceClient'
import { lazy, Suspense, useDeferredValue, useEffect, useId, useMemo, useRef, useState, type ReactNode } from 'react'
import type { Body } from './BodyEditor'
import { useText } from './Display'
import {noteReferences,stableNoteHref} from './StableNoteLink'
import {SurfaceNoteActions} from './V2RSurfacePanels'
import './r08.css'
import {NavigationDesk,type DeskRequest,type GlobalGraphState} from './V2RNavigationDesk'
import {V2RMacroMap} from './V2RMacroMap'
import {ContributionHistory,CoreLedger,GrowthSummary,TodaySummary,useWorkbenchStatus} from './V2RWorkbenchOverview'
import type {NavigationSnapshot} from './V2RNavigationClient'
import {V2RNoteReader,type ReaderReference} from './V2RNoteReader'
import {LibraryPrivacyCard,LibraryOwnership,LibraryHistory,LibraryDisclosure,LibraryMatchSnippet} from './V2RLibraryPanels'
import {readLibraryNote,readerAttachments,downloadLocalAttachment,searchLibrary,matchForReader,type LibraryDetail,type LibrarySearch,type LibraryHit} from './V2RLibraryClient'
import {C6GuideBadge} from './C6GuideVisual'
import {activeWorkbenchBodies,archivedBodyIds} from './V2RActiveCelestials'
import './v2r-workbench.css'
import {ConstructionAction,GrowthEvent,HomeBoards,RecentLearning,useLearningOverview,type VerificationTarget} from './G3HomeOverview'
import {E5MasteryOverview} from './E5MasteryOverview'
import {E7GrowthOverview} from './E7GrowthOverview'
import {E7GrowthReports} from './E7GrowthReports'
import type {E7GrowthActions} from './E7GrowthPlayback'
import {ReviewRevivalFeedback,useReviewRevival} from './E6ReviewFeedback'
import {createReviewQuestionIntent,type ReviewQuestionIntent} from './ReviewQuestionFocus'
import './v2r-home.css'

const E6ReviewPanel = lazy(() => import('./E6ReviewPanel').then(module => ({default: module.E6ReviewPanel})))
const PlanetLifecycle=lazy(()=>import('./V2RPlanetLifecycle').then(module=>({default:module.V2RPlanetLifecycle})))
const pageSize = 24

export type V2RNoteTarget = { noteId?: string, bodyId?: string, query?: string, create?: boolean }
export type V2RCelestialKind = '星系' | '行星' | '卫星'
export type V2RWorkbenchProps = {
  compactAvailable?:boolean; managedAvailable?:boolean; bulkAvailable?:boolean; publishAvailable?:boolean; managedActivationEpoch?:number; compactSuspended?:boolean; compactPolicyRevision?:number
  workspace: { name: string, path: string }; token: string; bodies: Body[]
  onCreate: (kind: V2RCelestialKind, parent: string) => void
  onEditBody: (body: Body) => void
  onOpenUniverse: (focusId?: string) => void
  onExploreDemo: () => void
  onCloseWorkspace: () => void
  onOpenNotes: (target?: V2RNoteTarget) => void
  onOpenToday?: () => void
  onOpenVerification?:(target:VerificationTarget)=>void
  globalGraphs?:GlobalGraphState
  onExpandGraph?:(graphId?:string,focus?:string[])=>void
  onPreviewGlobalImport?:(graphId:string,version:number,selected:string[])=>void
  openGlobalRequest?:{graphId:string;serial:number}
  openLearningRequest?:{goalId:string;serial:number}
  onOpenAssessment?:(target:E1AssessmentTarget & {plotId?:string;criterionIndex?:number})=>void
  onOpenGraph?: (body: Body) => void
  onOpenGuide?: () => void
  onOpenReaderGuide?:()=>void
  guideName?:string
  onOpenTasks?:()=>void
  onOpenManagement?: () => void
  notesRevision?: number
  dashboardRevision?: number
  onOpenSuggestions?:(target?:D2MaintenanceTarget)=>void
  onOpenRelationInspect?:(target:D3NoteTarget)=>void
  onOpenReclassification?:(target?:D4ReclassificationTarget)=>void
  onOpenApproval?:(bodyId?:string)=>void
  onOpenDomain?:(bodyId?:string)=>void
  onOpenAnalysis?:(bodyId?:string)=>void
  projectEvidence?:ReactNode
  headerActions?: ReactNode
  language?: 'zh-CN' | 'en'
  initialBodyId?: string
  locateRevision?: number
  workspaceId?:string
  profileInstanceId?:string|null
  coldNote?:string|null
  onCloseColdNote?:()=>void
  onOpenPlot?:(planetId:string,plotId:string)=>void
  onPlanetLifecycleApplied?:(receipt:{changeId:string;bodies:Body[]})=>void
  onSurfaceChanged?:()=>void
}

type AINoteMetadata={kind:'ai';origin:'guide-reply';replyId:string;replyDigest:string;promptDigest:string;model:string;mode:'local'|'online';createdAt:string;candidateTopic?:string}
type LocalNote = {id: string, body: string, source: string,metadata?:AINoteMetadata}
function isAINote(note:LocalNote){return note.metadata?.kind==='ai'}
type NoteMount='unmounted'|'owned'|'reference'|'unavailable'
type Association={mount:NoteMount;owners:string[];references:string[]}
function noteAssociations(snapshot:NavigationSnapshot|undefined){
  const result=new Map<string,{owners:Set<string>;references:Set<string>}>()
  if(!snapshot)return result
  function entry(id:string){let row=result.get(id);if(!row){row={owners:new Set(),references:new Set()};result.set(id,row)}return row}
  for(const plot of snapshot.plots){
    for(const id of new Set([plot.noteId,plot.sourceNoteId]))if(id)entry(id).owners.add(plot.id)
    for(const id of new Set(plot.noteIds))if(id)entry(id).references.add(plot.id)
  }
  return result
}
function mountOf(noteId:string,snapshot:NavigationSnapshot|undefined,associations:ReturnType<typeof noteAssociations>):Association{
  if(!snapshot)return {mount:'unavailable',owners:[],references:[]}
  const row=associations.get(noteId),owners=[...(row?.owners??[])],references=[...(row?.references??[])].filter(id=>!row?.owners.has(id))
  return {mount:owners.length?'owned':references.length?'reference':'unmounted',owners,references}
}
type Structure = {aliases: Record<string, string>, links: {node: string, target: string, kind: string}[]}
type IndexedNote = LocalNote & {title: string, projections: Set<string>, searchable: string}
type Snapshot = {path: string, notes: IndexedNote[], structure:Structure}
type WorkbenchSection='workbench'|'knowledge'|'learning'|'core'
const mainSections:readonly {id:WorkbenchSection;label:string}[]=[{id:'workbench',label:'工作台'},{id:'knowledge',label:'知识库'},{id:'learning',label:'学习'},{id:'core',label:'认知核心'}]
type Destination = {growthPlotId?:string, scopeId: string, query: string, bodyPage: number, notePage: number, aiNotePage:number, section:WorkbenchSection}
const home: Destination = {scopeId: '', query: '', bodyPage: 0, notePage: 0, aiNotePage:0, section:'workbench'}

const normalize = (value: string) => value.normalize('NFKC').toLowerCase()
const titleOf = (body: string) => (body.match(/\S[^\r\n]*/)?.[0] ?? '').replace(/^#{1,6}\s+/, '').trim()

/** Count original local notes, never their references or merged copies. */
function indexNotes(raw: LocalNote[], {aliases, links}: Structure): IndexedNote[] {
  const rawIds = new Set(raw.map(n => n.id))
  const targets = new Map<string, IndexedNote>()
  for (const note of raw) {
    if (Object.hasOwn(aliases, note.id)) continue
    targets.set(note.id, {...note, title: titleOf(note.body), projections: new Set(),
      searchable: normalize(note.id + '\n' + note.source + '\n' + note.body + (isAINote(note)?'\n'+(note.metadata?.candidateTopic??'')+'\nAI 笔记向导回复':''))})
  }
  for (const note of raw) {
    if (!Object.hasOwn(aliases, note.id)) continue
    const target = targets.get(aliases[note.id])
    if (target) target.searchable += '\n' + normalize(note.id + '\n' + note.source + '\n' + note.body)
  }
  for (const link of links) {
    if (link.kind !== '投影' || !rawIds.has(link.node)) continue
    targets.get(Object.hasOwn(aliases, link.node) ? aliases[link.node] : link.node)?.projections.add(link.target)
  }
  return [...targets.values()]
}

function classify(body: Body, byId: Map<string, Body>): V2RCelestialKind | '天体' {
  if (body.kind === '星系') return '星系'
  const typed = (body as Body & {celestial?: string}).celestial
  if (typed === '卫星' || typed === '行星') return typed
  const parent = byId.get(body.parent)
  if (parent?.kind === '星系') return '行星'
  if (parent?.kind === '天体' && byId.get(parent.parent)?.kind === '星系' &&
      (parent as Body & {celestial?: string}).celestial !== '卫星') return '卫星'
  return '天体'
}

const english: Record<string, string> = {
  '建星与建域审批':'Planet and domain approval','复习评估':'Review assessment','今日行动':"Today's actions",'今日计划':"Today's plan",'暂无安排':'No plan scheduled','项':'items','正在读取学习记录…':'Loading learning records…','学习记录暂不可用':'Learning records unavailable','学习路线':'Learning route','查看安排':'View plan','查看路线':'View route',
  '知识工作台': 'Knowledge workbench', '个人宇宙': 'Personal universe', '管理': 'Manage',
  'AI 向导': 'AI guide', '关闭工作区': 'Close workspace', '认知核心': 'Cognition core',
  '工作区概览': 'Workspace overview', '星系': 'Galaxy', '行星': 'Planet', '卫星': 'Moon',
  '天体': 'Celestial body', '星系数量': 'Galaxies', '行星数量': 'Planets', '本地笔记数量': 'Local notes',
  '读取失败': 'Unavailable', '正在读取…': 'Loading…', '正在查找…': 'Searching…',
  '搜索知识、星系或天体': 'Search notes, galaxies or celestial bodies', '名称、笔记原文或来源':
    'Name, note content or source', '清除搜索': 'Clear search', '今日复习': 'Review today',
  '今日安排': "Today's plan", '捕获想法': 'Capture an idea', '高级笔记工具': 'Advanced note tools',
  '查看三维宇宙': 'View 3D universe', '查看三维场景': 'View 3D scene', '体验演示宇宙': 'Explore demo universe',
  '新建星系': 'Create galaxy', '新建行星': 'Create planet', '添加卫星': 'Add moon',
  '编辑天体': 'Edit celestial body', '知识关系图': 'Knowledge graph', '返回上一级': 'Go back',
  '天体导航': 'Celestial navigation', '全宇宙': 'Universe', '尚未创建天体': 'No celestial bodies yet',
  '你可以手动创建，也可以先与向导讨论。这里不会自动导入示例学科。':
    'Create a galaxy yourself, or start by talking to the guide. Example subjects are never imported automatically.',
  '没有下级天体': 'No child celestial bodies', '搜索结果': 'Search results',
  '搜索范围：当前工作区': 'Searching this workspace', '未找到匹配的天体': 'No matching celestial bodies',
  '管理恒星': 'Management star', '每个星系由一颗恒星管理。': 'Each galaxy has one management star.',
  '当前星系': 'Current galaxy', '直属行星': 'Direct planets', '直属行星的卫星': 'Moons of direct planets', 
  '下级天体': 'Child celestial bodies', '工作区笔记': 'Workspace notes',
  '该范围内的笔记': 'Notes in this area', '包含下级天体的关联笔记': 'Includes notes linked to descendants',
  '笔记搜索结果': 'Note search results', '尚无笔记': 'No notes yet',
  '该范围暂未关联笔记': 'No linked notes yet', '未找到匹配的笔记': 'No matching notes',
  '暂时无法读取当前工作区的笔记。': 'The notes in this workspace could not be loaded.',
  '重试读取笔记': 'Retry loading notes', '上一页': 'Previous page', '下一页': 'Next page',
  '笔记分页': 'Note pages', '天体分页': 'Celestial pages', '无标题笔记': 'Untitled note',
  '阅读笔记': 'Read note', '返回笔记列表': 'Back to note list', '编辑笔记': 'Edit note',
  'Markdown 原文': 'Original Markdown', '来源': 'Source', '未注明来源': 'No source provided',
  '此笔记已更改或不在当前工作区。': 'This note changed or is not in this workspace.',
  '返回知识工作台': 'Back to knowledge workbench',
  '关系与变更审批':'Relations and change review','工作台':'Workbench','知识库':'Knowledge library','学习':'Learning','设置':'Settings','更多':'More','天体操作':'Celestial actions','笔记工具':'Note tools','打开笔记档案':'Open note library',
  '我的知识宇宙':'My knowledge universe','无需三维即可探索知识、阅读和复习。':'Explore your knowledge, read and review without 3D.',
  '二维星图':'2D universe map','文明成长':'Civilization growth','仅统计实际知识地块':'Actual knowledge plots only','已收录知识（去重）':'Unique collected knowledge',
  '地块':'plots','实际街区':'districts','待建地块':'Pending construction','核验解锁 · 建设中':'Verified unlock · Under construction','来源或状态待复核':'Source or status requires review',
  '尚未记录':'Not recorded','建成、升级':'Completed, upgraded','近期增长、成长事件与装饰统计尚未记录。建设中不代表已经建成。':'Recent growth, growth events and decorations are not recorded yet. Under construction does not mean complete.',
  '查看知识地块':'Browse knowledge plots','今日继续':'Continue today','待复习':'Due reviews','正在读取复习队列…':'Loading review queue…','复习队列读取失败':'Review queue unavailable',
  '下一步任务':'Next tasks','安排读取失败':'Plan unavailable','今日已完成':'Completed today','分钟待办（含逾期）':'pending minutes (including overdue)','分钟':'min','逾期':'Overdue','没有到期的计划任务':'No due tasks',
  '刷新概览':'Refresh overview','巡检与建议':'Inspection and suggestions','知识索引':'Knowledge index','打开计划与回响':'Open planner and recall','计划与回响':'Plan and recall','查看建议':'View suggestions','核心管理':'Core management',
  '提问与整理':'Ask and organize','从向导讨论知识，或记录一个待整理的想法。':'Discuss knowledge with the guide or capture an idea to organize later.',
  '快速浏览':'Quick browse','所有统计依据实际数据，不代表掌握比例。':'Counts reflect actual data, not mastery percentages.',

  '个人笔记':'Personal notes','AI 笔记':'AI notes','待整理 · AI 笔记':'AI notes inbox','暂无个人笔记':'No personal notes','暂无 AI 笔记':'No AI notes','暂无未挂载 AI 笔记':'No unmounted AI notes',
  '未挂载':'Unmounted','已挂载 · 正式知识地块':'Attached to formal knowledge plot','已引用 · 尚无独立主归属':'Referenced, without its own primary plot','挂载状态待确认':'Placement status unavailable',
  '向导回复':'Guide reply','候选主题':'Candidate topic','未指定主题':'Unspecified topic','向导回复 ID':'Guide reply ID','AI 来源与记载':'AI origin and record','生成模型':'Model','服务模式':'Service mode','本地服务':'Local service','在线服务':'Online service','生成时间':'Created at','来源核验标识':'Source verification IDs','回复摘要指纹':'Reply digest','提示摘要指纹':'Prompt digest',
  'AI 笔记分页':'AI note pages','候选主题只用于整理，不创建知识、不计掌握度。':'Candidate topics are organizational labels, not created knowledge or mastery.',

}

function Icon({type}: {type: 'galaxy' | 'planet' | 'note'}) {
  return <svg aria-hidden="true" focusable="false" width="23" height="23" viewBox="0 0 24 24"
    fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">
    {type === 'galaxy'
      ? <><path d="M12 2v20M2 12h20M5 5l14 14M19 5 5 19"/><circle cx="12" cy="12" r="4"/></>
      : type === 'planet'
        ? <><circle cx="12" cy="12" r="6"/><path d="M4.2 16.7c-2 0-2.5-1.1-1.2-2.5l3.3-2.6m11.4-1.5 2.5-1c2-.6 2.8.5 1.3 1.9-2.8 2.7-10.2 5.8-14.2 5.9"/></>
        : <path d="M6 3.5h9l4 4V21H6zM15 3.5V8h4M9 12h7M9 16h7"/>}
  </svg>
}

function ManagementStar({galaxy, children, byId, t, openRequest}: {
  galaxy: Body, children: Map<string, Body[]>, byId: Map<string, Body>, t: (s: string)=>string,openRequest:number
}) {
  const [expanded, setExpanded] = useState(false)
  const detailId = useId()
  const button=useRef<HTMLButtonElement>(null)
  const seen=useRef(openRequest)
  useEffect(()=>{if(openRequest!==seen.current){seen.current=openRequest;setExpanded(true);button.current?.focus()}},[openRequest])
  const directPlanets = expanded
    ? (children.get(galaxy.id) ?? []).filter(body => classify(body, byId) === '行星')
    : []
  const moons = expanded
    ? directPlanets.reduce((count, planet) => count +
        (children.get(planet.id) ?? []).filter(body => classify(body, byId) === '卫星').length, 0)
    : 0
  return <div className="v2rw-management-star" data-management-star-id={'management-star:' + galaxy.id}>
    <button ref={button} type="button" className="v2rw-star-trigger" aria-label={t('管理恒星')}
      aria-expanded={expanded} aria-controls={detailId} onClick={() => setExpanded(open => !open)}>
      <span className="v2rw-icon v2rw-icon-galaxy"><Icon type="galaxy"/></span>
      <span><strong>{t('管理恒星')}</strong><small>{t('每个星系由一颗恒星管理。')}</small></span>
      <span className="v2rw-star-chevron" aria-hidden="true">{expanded ? '▴' : '▾'}</span>
    </button>
    <div id={detailId} hidden={!expanded}>
      {expanded && <dl className="v2rw-star-detail" data-management-star-detail>
        <div><dt>{t('当前星系')}</dt><dd>{galaxy.name}</dd></div>
        <div><dt>{t('直属行星')}</dt><dd>{directPlanets.length}</dd></div>
        <div><dt>{t('直属行星的卫星')}</dt><dd>{moons}</dd></div>
      </dl>}
    </div>
  </div>
}

function mountLabel(mount:NoteMount,t:(s:string)=>string){return t(mount==='owned'?'已挂载 · 正式知识地块':mount==='reference'?'已引用 · 尚无独立主归属':mount==='unavailable'?'挂载状态待确认':'未挂载')}
function AINoteProvenance({note,association,plots,t}:{note:LocalNote;association:Association;plots:NavigationSnapshot['plots'];t:(s:string)=>string}){
  const meta=note.metadata
  if(meta?.kind!=='ai')return null
  return <section className="v2rw-ai-provenance" data-ai-note-provenance data-ai-note-origin={meta.origin} data-ai-reply-id={meta.replyId} aria-label={t('AI 来源与记载')}>
    <div className="v2rw-ai-meta-heading"><span className="v2rw-note-badge">{t('AI 笔记')}</span><strong>{mountLabel(association.mount,t)}</strong></div>
    <dl>
      <div><dt>{t('候选主题')}</dt><dd>{meta.candidateTopic||t('未指定主题')}</dd></div>
      <div><dt>{t('来源')}</dt><dd>{t('向导回复')}</dd></div>
      <div><dt>{t('向导回复 ID')}</dt><dd>{meta.replyId}</dd></div>
      <div><dt>{t('生成模型')}</dt><dd>{meta.model}</dd></div>
      <div><dt>{t('服务模式')}</dt><dd>{t(meta.mode==='local'?'本地服务':'在线服务')}</dd></div>
      <div><dt>{t('生成时间')}</dt><dd><time dateTime={meta.createdAt}>{meta.createdAt}</time></dd></div>
    </dl>
    <details><summary>{t('来源核验标识')}</summary><dl>
      <div><dt>{t('回复摘要指纹')}</dt><dd>{meta.replyDigest}</dd></div>
      <div><dt>{t('提示摘要指纹')}</dt><dd>{meta.promptDigest}</dd></div>
    </dl></details>
    {association.owners.length>0&&<div className="v2rw-ai-plot-ids" aria-label={t('已挂载 · 正式知识地块')}>{association.owners.map(id=><span key={id} data-ai-owner-plot-id={id}>{plots.find(plot=>plot.id===id)?.name??id}</span>)}</div>}
    <p className="v2rw-caption">{t('候选主题只用于整理，不创建知识、不计掌握度。')}</p>
  </section>
}

export function V2RWorkbench(props: V2RWorkbenchProps) {
  const route=new URLSearchParams(window.location.search)
  if(route.get('view')==='known-note'){
    const id=props.workspaceId, note=route.get('knownNote')??undefined
    const exact=(key:string,value:string)=>route.getAll(key).length===1&&route.get(key)===value
    if(props.coldNote!==undefined||!props.compactAvailable||!id||!props.token||!canonicalKnownId(note)||!exact('knownNote',note)||!exact('view','known-note')||
      !exact('summaryWorkspace',id)||!exact('summaryProfile',props.profileInstanceId??''))
      return <main className="v2rw-f2-page"><h1>{props.language==='en'?'Record unavailable in this workspace':'当前工作区不能打开此轻量记录'}</h1><a href="/">{props.language==='en'?'Back to workbench':'返回工作台'}</a></main>
    return <F2KnownNote path={props.workspace.path} token={props.token} workspaceId={id} profileInstanceId={props.profileInstanceId} noteId={note}
      language={props.language} suspended={props.compactSuspended} policyRevision={props.compactPolicyRevision} notesRevision={props.notesRevision} dashboardRevision={props.dashboardRevision}/>
  }
  if(route.get('view')==='compact'&&props.coldNote===undefined){
    const id=props.workspaceId
    if(!props.compactAvailable||!id||!props.token||route.get('summaryWorkspace')!==id||route.get('summaryProfile')!==(props.profileInstanceId??''))return <main className="v2rw"><h1>{props.language==='en'?'Compact workbench unavailable':'当前工作区未启用轻量工作台'}</h1><a href="/">{props.language==='en'?'Full workbench':'返回完整工作台'}</a></main>
    return <Suspense fallback={<p role="status">{props.language==='en'?'Opening workbench…':'正在打开工作台…'}</p>}><F2CompactHome key={JSON.stringify([props.workspace.path,id,props.profileInstanceId])} {...props} workspaceId={id}/></Suspense>
  }
  if(route.get('view')==='title-index'&&props.coldNote===undefined){
    const id=props.workspaceId, owner=route.get('catalogWorkspace')
    const direct=route.has('compactCatalog')
    const exact=(key:string,value:string)=>route.getAll(key).length===1&&route.get(key)===value
    if(!id||id!==owner||!exact('view','title-index')||!exact('catalogWorkspace',id)||
      route.has('catalogProfile')&&!exact('catalogProfile',props.profileInstanceId??'')||
      direct&&(!props.compactAvailable||!props.token||!exact('compactCatalog','1')||!exact('catalogProfile',props.profileInstanceId??'')))return <main className="v2rw-f2-page"><h1>当前工作区不能打开这个目录</h1><a href="/">返回工作台</a></main>
    return <F2TitleLookup key={JSON.stringify([props.workspace.path,id,props.profileInstanceId,props.notesRevision,props.dashboardRevision])}
      path={props.workspace.path} token={props.token} workspaceId={id} name={props.workspace.name} directRead={direct} profileInstanceId={props.profileInstanceId}
      managedAvailable={props.managedAvailable} bulkAvailable={props.bulkAvailable} publishAvailable={props.publishAvailable} activationEpoch={props.managedActivationEpoch} policyRevision={props.compactPolicyRevision} suspended={props.compactSuspended} language={props.language}/>
  }
  return <Workbench key={JSON.stringify([props.workspace.path,props.workspaceId??null,props.profileInstanceId??null])} {...props}/>
}

function Workbench(props: V2RWorkbenchProps) {
  const {workspace, bodies:workspaceBodies, token, onCreate, onEditBody, onOpenUniverse, onExploreDemo,
    onCloseWorkspace, onOpenNotes, onOpenToday, onOpenGraph, onOpenGuide, onOpenManagement,
    notesRevision,dashboardRevision, initialBodyId, locateRevision, language, headerActions,workspaceId,profileInstanceId,coldNote,onCloseColdNote,onOpenPlot,onSurfaceChanged,onOpenSuggestions,onOpenRelationInspect,onOpenReclassification,onOpenApproval,onOpenDomain,onOpenAnalysis,onOpenReaderGuide,guideName,onOpenTasks,onPlanetLifecycleApplied} = props
  const archivedIds=useMemo(()=>archivedBodyIds(workspaceBodies),[workspaceBodies])
  const bodies=useMemo(()=>activeWorkbenchBodies(workspaceBodies,archivedIds),[workspaceBodies,archivedIds])
  const fallback = useText()
  const t = (text: string) => language === 'en' ? english[text] ?? fallback(text) : fallback(text)
  const [destination, setDestination] = useState<Destination>(() => initialBodyId ? {...home, scopeId: initialBodyId,section:'knowledge'} : home)
  const [history, setHistory] = useState<Destination[]>([])
  const [starOpenRequest,requestStar]=useState(0)
  const overview=useWorkbenchStatus(workspace.path,workspaceId,notesRevision,dashboardRevision)
  const [panel, setPanel] = useState<{kind: 'note', id: string,plotId?:string,hit?:LibraryHit} | {kind: 'review',unitId?:string,knowledgeId?:string,openQuestionIntent?:ReviewQuestionIntent}|{kind:'navigation'|'contributions'} | undefined>(()=>
    coldNote!==undefined?{kind:'note',id:coldNote??''}:undefined)
  const [navMounted,mountNav]=useState(false)
  const lastGlobalRequest=useRef<number|undefined>(undefined),lastLearningRequest=useRef<number|undefined>(undefined)
  const [navReturn,setNavReturn]=useState(false)
  const navNoteOrigin=useRef<{scroll:number,element:HTMLElement|null}|undefined>(undefined)
  const [cold,setCold]=useState(coldNote!==undefined)
  const [referenceHistory,setReferenceHistory]=useState<{id:string,scroll:number,link:string,plotId?:string,hit?:LibraryHit}[]>([])
  const [inboxOpen,setInboxOpen]=useState(false)
  const needNoteCatalog=destination.section==='knowledge'||!!destination.query.trim()||panel?.kind==='note'||panel?.kind==='navigation'||(destination.section==='core'&&inboxOpen)
  const [snapshot, setSnapshot] = useState<Snapshot>()
  const [failedPath, setFailedPath] = useState('')
  const [retry, setRetry] = useState(0)
  const lastLocate = useRef(locateRevision)
  const panelHeading = useRef<HTMLHeadingElement>(null)
  const scopeHeading = useRef<HTMLHeadingElement>(null)
  const destinationHeading = useRef<HTMLHeadingElement>(null)
  const focusScope = useRef(false)
  const focusNotes = useRef(false)
  const opener = useRef<HTMLElement>(null)
  const openReviewFocus=useRef<ReviewQuestionIntent|undefined>(undefined)
  useEffect(()=>()=>{openReviewFocus.current?.cancel()},[])
  const restoreFocus = useRef(false)
  const input = useRef<HTMLInputElement>(null)
  useEffect(()=>{
    const request=props.openGlobalRequest;if(!request||request.serial===lastGlobalRequest.current)return
    lastGlobalRequest.current=request.serial;const origin=destinationHeading.current??(document.activeElement instanceof HTMLElement?document.activeElement:null)
    if(destination.section!=='knowledge')navigate({...destination,section:'knowledge'})
    if(origin)showPanel({kind:'navigation'},origin);else{mountNav(true);setNavReturn(false);setPanel({kind:'navigation'})}
  },[props.openGlobalRequest?.serial])
  useEffect(()=>{
    const request=props.openLearningRequest;if(!request||request.serial===lastLearningRequest.current)return
    lastLearningRequest.current=request.serial;const origin=destinationHeading.current??(document.activeElement instanceof HTMLElement?document.activeElement:null)
    if(destination.section!=='knowledge')navigate({...destination,section:'knowledge'})
    if(origin)showPanel({kind:'navigation'},origin);else{mountNav(true);setNavReturn(false);setPanel({kind:'navigation'})}
  },[props.openLearningRequest?.serial])

  useEffect(() => {
    if(!needNoteCatalog){setSnapshot(undefined);setFailedPath('');return}
    const controller = new AbortController()
    const path = workspace.path
    setFailedPath('')
    const query = '?' + new URLSearchParams({path}).toString()
    const fetchLocal = async (url: string) => {
      const response = await fetch(url + query, {signal: controller.signal, cache: 'no-store'})
      if (!response.ok) throw Error()
      return response.json()
    }
    void Promise.all([fetchLocal('/api/v1/notes'), fetchLocal('/api/v1/structure')]).then(([notes, structure]) => {
      if (controller.signal.aborted) return
      if (!Array.isArray(notes) || !structure || !Array.isArray(structure.links) ||
          !structure.aliases || typeof structure.aliases !== 'object') throw Error()
      setSnapshot({path, notes: indexNotes(notes, structure),structure})
    }).catch(() => {
      if (!controller.signal.aborted) {
        setFailedPath(path)
        setSnapshot(current => current?.path === path ? undefined : current)
      }
    })
    return () => controller.abort()
  }, [workspace.path, retry, notesRevision, needNoteCatalog])

  const {byId, children, galaxies, planets} = useMemo(() => {
    const byId = new Map(bodies.map(b => [b.id, b]))
    const children = new Map<string, Body[]>()
    let galaxies = 0
    let planets = 0
    for (const body of byId.values()) {
      const siblings = children.get(body.parent)
      if (siblings) siblings.push(body)
      else children.set(body.parent, [body])
      const kind = classify(body, byId)
      if (kind === '星系') galaxies++
      if (kind === '行星') planets++
    }
    return {byId, children, galaxies, planets}
  }, [bodies])
  useEffect(() => {
    if (lastLocate.current === locateRevision || !initialBodyId || !byId.has(initialBodyId)) return
    lastLocate.current = locateRevision
    focusScope.current = true
    setPanel(undefined)
    setReferenceHistory([])
    if(cold){setCold(false);onCloseColdNote?.()}
    if (destination.scopeId !== initialBodyId || destination.query) {
      setHistory(previous => [...previous, destination])
    }
    setDestination({...home, scopeId:initialBodyId,section:'knowledge'})
  }, [byId, initialBodyId, locateRevision, destination])

  const scope = byId.get(destination.scopeId)
  const scopeKind = scope ? classify(scope, byId) : undefined
  const ancestors = useMemo(() => {
    const names: Body[] = []
    const seen = new Set<string>()
    let parent = scope ? byId.get(scope.parent) : undefined
    while (parent && !seen.has(parent.id)) {
      seen.add(parent.id)
      names.unshift(parent)
      parent = byId.get(parent.parent)
    }
    return names
  }, [scope, byId])
  const descendants = useMemo(() => {
    const ids = new Set<string>()
    if (!scope) return ids
    const walk = [scope.id]
    while (walk.length) {
      const top = walk.pop()!
      if (ids.has(top)) continue
      ids.add(top)
      for (const child of children.get(top) ?? []) walk.push(child.id)
    }
    return ids
  }, [scope, children])

  const delayedQuery = useDeferredValue(destination.query)
  const query = normalize(delayedQuery.trim())
  const [mapRequested,requestMap]=useState(false)
  useEffect(()=>{
    if(mapRequested&&!query){
      const map=document.getElementById('r08-map')
      map?.focus()
      map?.scrollIntoView?.({block:'start'})
      requestMap(false)
    }
  },[mapRequested,query])
  const deferred = delayedQuery !== destination.query
  const [serverSearch,setServerSearch]=useState<{query:string;data:LibrarySearch}>()
  useEffect(()=>{
    setServerSearch(undefined)
    if(!query)return
    const controller=new AbortController(),timer=window.setTimeout(()=>void searchLibrary(workspace.path,delayedQuery.trim(),undefined,controller.signal,token).then(data=>{if(!controller.signal.aborted)setServerSearch({query,data})}).catch(()=>{}),120)
    return()=>{window.clearTimeout(timer);controller.abort()}
  },[workspace.path,query,token,notesRevision])
  const searchHits=useMemo(()=>new Map((serverSearch?.query===query?serverSearch.data.results:[]).map(hit=>[hit.noteId,hit])),[serverSearch,query])
  const searchRank=useMemo(()=>new Map([...searchHits.keys()].map((id,index)=>[id,index])),[searchHits])
  const notes = snapshot?.path === workspace.path ? snapshot.notes : undefined
  const failed = failedPath === workspace.path
  const listedNote = panel?.kind === 'note' ? notes?.find(record => record.id ===
    (snapshot&&Object.hasOwn(snapshot.structure.aliases,panel.id)?snapshot.structure.aliases[panel.id]:panel.id)) : undefined
  const [library,setLibrary]=useState<LibraryDetail>(),[libraryError,setLibraryError]=useState(''),[libraryRetry,refreshLibrary]=useState(0)
  const contextPlot=panel?.kind==='note'?panel.plotId:undefined
  useEffect(()=>{
    setLibrary(undefined);setLibraryError('')
    if(!listedNote)return
    const controller=new AbortController()
    readLibraryNote(workspace.path,listedNote.id,controller.signal,contextPlot).then(result=>{
      if(result.resolvedId!==listedNote.id)throw Error('笔记身份已变化，请刷新。')
      if(!controller.signal.aborted)setLibrary(result)
    }).catch(e=>{if(!controller.signal.aborted)setLibraryError(e instanceof Error?e.message:'资料读取失败。')})
    return ()=>controller.abort()
  },[workspace.path,listedNote?.id,contextPlot,notesRevision,libraryRetry])
  const note=listedNote&&library?.resolvedId===listedNote.id?{...listedNote,...library.note,metadata:library.note.metadata as AINoteMetadata|undefined,title:titleOf(library.note.body)}:undefined
  const currentLibrary=library?.resolvedId===note?.id?library:undefined
  const noteLinks=useMemo(()=>{
    if(!note)return []
    const refs=new Map<string,ReaderReference>(noteReferences(note.body,workspaceId).map(item=>[item.noteId,{...item,missing:!notes?.some(n=>n.id===item.noteId||n.id===snapshot?.structure.aliases[item.noteId])}]))
    for(const link of snapshot?.structure.links??[]){
      if(link.kind==='投影')continue
      const other=link.node===note.id?link.target:link.target===note.id?link.node:undefined
      if(other&&other!==note.id&&!refs.has(other)){
        refs.set(other,{noteId:other,title:notes?.find(item=>item.id===other)?.title||'失效的关联笔记',missing:!notes?.some(n=>n.id===other)})
      }
    }
    refs.delete(note.id)
    return [...refs.values()]
  },[note,workspaceId,snapshot,notes])
  const visibleBodies = useMemo(() => query
    ? [...byId.values()].filter(body => normalize(body.name).includes(query) || normalize(body.id).includes(query))
    : children.get(scope?.id ?? '') ?? [], [byId, children, query, scope?.id])
  const visibleNotes = useMemo(() => {
    if (!notes) return []
    if(query)return notes.filter(note=>searchHits.has(note.id)||note.searchable.includes(query)).sort((a,b)=>(searchRank.get(a.id)??Number.MAX_SAFE_INTEGER)-(searchRank.get(b.id)??Number.MAX_SAFE_INTEGER))
    if (!scope) return archivedIds.size?notes.filter(note=>!note.projections.size||[...note.projections].some(id=>!archivedIds.has(id))):notes
    return notes.filter(note => [...note.projections].some(id => descendants.has(id)))
  }, [notes, query, scope, descendants,searchHits,searchRank,archivedIds])

  useEffect(() => {
    if (panel) {
      panelHeading.current?.focus()
      return
    }
    if (restoreFocus.current) {
      restoreFocus.current = false
      if (opener.current?.isConnected) opener.current.focus()
      else input.current?.focus()
      opener.current = null
    }
    if(focusNotes.current){
      focusNotes.current=false
      document.getElementById('v2rw-notes-title')?.focus()
    }
    if (focusScope.current) {
      focusScope.current = false
      // Core has no directory heading: a vanished planet or growth button
      // should never strand keyboard focus on the document body.
      const target=scopeHeading.current??destinationHeading.current
      target?.focus({preventScroll:true})
    }
  }, [panel, destination])
  useEffect(()=>{if(panel?.kind!=='review'){openReviewFocus.current?.cancel();openReviewFocus.current=undefined}},[panel?.kind])

  function navigate(next: Destination) {
    focusScope.current = true
    setHistory(previous => [...previous, destination])
    setDestination(next.scopeId&&next.section==='workbench'?{...next,section:'knowledge'}:next)
  }
  function selectSection(section:WorkbenchSection){
    if(section===destination.section)return
    if(section==='core'){mapCore();return}
    if(destination.section==='core'&&history.at(-1)?.section===section){back();return}
    setDestination(previous=>({...previous,section,query:section==='knowledge'?previous.query:''}))
  }
  function selectMapBody(id:string){
    if(!id||!byId.has(id)||id===destination.scopeId)return
    navigate({...home,scopeId:id,section:'knowledge'})
  }
  function mapCore(){
    if(destination.scopeId||destination.section!=='core')navigate({...home,section:'core'})
  }
  function back() {
    const frame = history.at(-1)
    if (!frame) return
    focusScope.current = true
    setHistory(previous => previous.slice(0, -1))
    setDestination(frame)
  }
  function search(value: string) {
    setDestination(previous => ({...previous, query: value, bodyPage: 0, notePage: 0, aiNotePage:0, section:value.trim()?'knowledge':previous.section}))
  }
  function showPanel(next: NonNullable<typeof panel>, origin: HTMLElement) {
    openReviewFocus.current?.cancel();openReviewFocus.current=undefined
    // A targeted due-unit or knowledge click is explicit. Opening the generic
    // review list keeps the existing workbench heading focus.
    if(next.kind==='review'&&(next.unitId||next.knowledgeId)){
      const intent=createReviewQuestionIntent(origin,{openingHeading:()=>panelHeading.current,deferViewport:true})
      openReviewFocus.current=intent;next={...next,openQuestionIntent:intent}
    }
    if(next.kind==='navigation')mountNav(true)
    setNavReturn(false)
    opener.current = origin
    setReferenceHistory([])
    setCold(false)
    setPanel(next)
  }
  function followReference(noteId:string){
    if(panel?.kind!=='note'||panel.id===noteId)return
    setReferenceHistory(frames=>[...frames,{id:panel.id,scroll:window.scrollY,link:noteId,plotId:panel.plotId,hit:panel.hit}])
    // Resolve again in the active scope rather than trusting stale text after a move/deletion.
    setSnapshot(undefined);setRetry(value=>value+1)
    setPanel({kind:'note',id:noteId})
  }
  function closePanel() {
    openReviewFocus.current?.cancel();openReviewFocus.current=undefined
    const frame=referenceHistory.at(-1)
    if(frame&&panel?.kind==='note'){
      setReferenceHistory(frames=>frames.slice(0,-1))
      setPanel({kind:'note',id:frame.id,plotId:frame.plotId,hit:frame.hit})
      requestAnimationFrame(()=>{
        const link=Array.from(document.querySelectorAll<HTMLElement>('[data-note-ref-id],[data-reader-reference],[data-reader-reference-card]')).find(el=>(el.dataset.noteRefId??el.dataset.readerReference??el.dataset.readerReferenceCard)===frame.link)
        ;(link??panelHeading.current)?.focus({preventScroll:true})
        if(window.scrollY!==frame.scroll)window.scrollTo(0,frame.scroll)
      })
      return
    }
    if(navReturn&&panel?.kind==='note'){setNavReturn(false);setPanel({kind:'navigation'});const frame=navNoteOrigin.current;requestAnimationFrame(()=>{if(frame?.element?.isConnected)frame.element.focus({preventScroll:true});if(frame&&window.scrollY!==frame.scroll)window.scrollTo(0,frame.scroll)});return}
    if(cold){onCloseColdNote?.();setCold(false)}
    restoreFocus.current = true
    setPanel(undefined)
  }
  function onEscape(event: React.KeyboardEvent) {
    if (event.key === 'Escape' && !event.defaultPrevented) {
      event.stopPropagation()
      closePanel()
    }
  }

  function listPage(total: number, kind: 'bodyPage' | 'notePage'|'aiNotePage') {
    const count = Math.ceil(total / pageSize)
    const page = Math.min(Math.max(0, count - 1), destination[kind])
    const update = (next: number) => setDestination(previous => ({...previous, [kind]: next}))
    const start = page * pageSize
    const end = Math.min(total, start + pageSize)
    return {start, end, paginator: count > 1 && <nav className="v2rw-pagination"
      aria-label={t(kind==='aiNotePage'?'AI 笔记分页':kind === 'notePage' ? '笔记分页' : '天体分页')}>
      <button type="button" disabled={!page} onClick={() => update(page - 1)}>{t('上一页')}</button>
      <span>{start + 1}–{end} / {total}</span>
      <button type="button" disabled={page >= count - 1} onClick={() => update(page + 1)}>{t('下一页')}</button>
    </nav>}
  }

  const bodyPage = listPage(visibleBodies.length, 'bodyPage')
  const personalNotes=visibleNotes.filter(note=>!isAINote(note))
  const aiNotes=visibleNotes.filter(isAINote)
  const notePage = listPage(personalNotes.length, 'notePage')
  const aiNotePage=listPage(aiNotes.length,'aiNotePage')

  const heading = query ? t('搜索结果') : scope?.name ?? t('认知核心')
  // Align immediately with the authoritative body snapshot even if a prior
  // navigation GET is still in flight. Original note links stay readable.
  const activeNavigation=useMemo(()=>{
    const nav=overview.navigation
    if(nav.state!=='ready'||!archivedIds.size)return nav
    return {...nav,data:{...nav.data,planets:nav.data.planets.filter(p=>!archivedIds.has(p.id)),
      plots:nav.data.plots.filter(p=>!archivedIds.has(p.planetId))}}
  },[overview.navigation,archivedIds])
  const navData=activeNavigation.state==='ready'?activeNavigation.data:undefined
  const noteNavigation=overview.navigation.state==='ready'?overview.navigation.data:undefined
  const associations=useMemo(()=>noteAssociations(noteNavigation),[noteNavigation])
  const readAssociation=(entry:LocalNote)=>mountOf(entry.id,navData,associations)
  const inboxAI=useMemo(()=>(notes??[]).filter(entry=>isAINote(entry)&&
    (!entry.projections.size||[...entry.projections].some(id=>!archivedIds.has(id)))&&
    mountOf(entry.id,noteNavigation,associations).mount!=='owned'),[notes,noteNavigation,associations,archivedIds])
  const inboxPage=listPage(inboxAI.length,'aiNotePage')
  const section=destination.section
  // The cheap local summary can stay mounted, but hidden heavy reads must
  // not start until the user explicitly expands this section.
  const detailIdentity=JSON.stringify([workspace.path,workspaceId,profileInstanceId,section,scope?.id??''])
  const [expandedDetail,setExpandedDetail]=useState<string>()
  const detailOpen=expandedDetail===detailIdentity
  useEffect(()=>{setExpandedDetail(undefined)},[detailIdentity])

  const learningOverview=useLearningOverview(workspace.path,workspaceId, destination.growthPlotId || undefined,notesRevision,dashboardRevision)
  const learningSummary=learningOverview.summary
  const noteCount=notes?.length??(learningSummary.state==='ready'?learningSummary.data.localNoteCount:undefined)
  const metrics = [
    {label: '星系数量', value: galaxies, type: 'galaxy'},
    {label: '行星数量', value: planets, type: 'planet'},
    {label: '本地笔记数量', value: noteCount ?? t(failed||learningSummary.state==='unavailable'?'读取失败':learningSummary.state==='ready'?'尚未记录':'正在读取…'), type: 'note'},
  ] as const
  const [masteryRefresh,refreshMastery]=useState(0)
  // Only real active formal planet/galaxy scopes may own an E5 aggregate.
  const revival=useReviewRevival(JSON.stringify([workspace.path,workspaceId,profileInstanceId]),navData)
  const masteryScope=scopeKind==='星系'||scopeKind==='行星'?scope:scopeKind==='卫星'?byId.get(scope?.parent??''):undefined
  const masteryRevision=JSON.stringify([notesRevision,dashboardRevision,masteryRefresh])
  const constructionPlot=learningSummary.state==='ready'?navData?.plots.find(p=>p.id===learningSummary.data.target?.plotId):undefined
  const masteryChanged=()=>{overview.refresh();learningOverview.refresh();onSurfaceChanged?.()}
  const masteryOverview=workspaceId?<E5MasteryOverview access={{path:workspace.path,token,workspaceId,profileInstanceId}}
    scopeId={section==='core'?'universe':masteryScope?.id??'universe'} scopeName={section==='core'?undefined:masteryScope?.name} revision={masteryRevision}
    onOpenVerification={props.onOpenAssessment} onOpenReview={props.onOpenAssessment?target=>props.onOpenAssessment?.({...target,reviewKnowledgeId:target.knowledgeId}):undefined} onLocate={onOpenPlot} onChanged={masteryChanged}/>:undefined
  const growthRevision=(notesRevision??0)+(dashboardRevision??0)+masteryRefresh
  const growthActionProps:E7GrowthActions={
    onOpenVerification:props.onOpenAssessment,
    onOpenReview:props.onOpenAssessment?target=>{if(target.reviewUnitId||target.knowledgeId)props.onOpenAssessment?.({...(target.reviewUnitId?{reviewUnitId:target.reviewUnitId}:{}),...(target.knowledgeId?{knowledgeId:target.knowledgeId,reviewKnowledgeId:target.knowledgeId}:{})})}:undefined,
    onLocate:onOpenPlot?target=>onOpenPlot(target.planetId,target.plotId):undefined
  }
  const growthAccess={path:workspace.path,token,workspaceId,profileInstanceId}
  const galaxyNames=Object.fromEntries(bodies.filter(b=>b.kind==='星系').map(b=>[b.id,b.name]))
  // Keep formal mastery/coverage/exploration distinct from E7 resources and prosperity.
  const resourceOverview=workspaceId?<E7GrowthOverview access={growthAccess} scopeId={section==='core'?'universe':masteryScope?.id??'universe'} scopeName={section==='core'?undefined:masteryScope?.name} revision={growthRevision}
    compact={section!=='core'} externalCivilizationSummary galaxyNames={galaxyNames} onOpenReport={origin=>showPanel({kind:'contributions'},origin)} onChanged={masteryChanged} {...growthActionProps}/>:undefined
  const browseKnowledge=()=>navigate({...home,section:'knowledge'})
  const targetConstruction=(plotId:string)=>{setDestination(previous=>({...previous,growthPlotId:plotId}));requestAnimationFrame(()=>{const target=document.querySelector<HTMLElement>('[data-g3-construction]');target?.scrollIntoView?.({block:'nearest'});target?.focus()})}
  const browsing=section==='workbench'||section==='knowledge'
  const growthActions={
    selected:destination.growthPlotId||(learningSummary.state==='ready'?learningSummary.data.target?.plotId:undefined),
    select:(growthPlotId:string)=>setDestination(previous=>({...previous,growthPlotId})),
    onRead:(id:string,plotId:string,origin:HTMLElement)=>showPanel({kind:'note',id,plotId},origin),
    onLocate:onOpenPlot,
    hasNotes:noteCount===undefined?undefined:noteCount>0,
    onStart:onOpenPlot?()=>{
      if(noteCount===0){onOpenNotes({create:true,bodyId:section==='core'?undefined:scope?.id});return}
      if(section==='knowledge'&&!scope){document.getElementById('v2rw-notes-title')?.focus();return}
      navigate({...home,section:'knowledge'})
      focusScope.current=false
      focusNotes.current=true
    }:undefined,
    onDetails:onOpenPlot?showNavigation:undefined,
  }
  const [deskRequest,setDeskRequest]=useState<DeskRequest>()
  const proofId=destination.growthPlotId
  const proof=navData?.plots.find(p=>p.id===proofId&&!p.sourceMissing&&p.noteId)
  const route=navData?.routes.find(r=>r.scheduled)??navData?.routes[0]
  const today=learningSummary.state==='ready'?learningSummary.data.learning:undefined
  function openDesk(origin:HTMLElement,view:DeskRequest['view']){
    setDeskRequest({view,query:destination.query.trim()})
    showNavigation(origin)
  }
  const routeLink=onOpenPlot&&<button type="button" className="r08-route" onClick={e=>openDesk(e.currentTarget,'learning')}>
    {t('学习路线')} · {route?.scope||t(!navData?'查看安排':'查看路线')} ↗
  </button>
  function showNavigation(origin:HTMLElement){showPanel({kind:'navigation'},origin)}
  const showReview=(origin:HTMLElement)=>showPanel({kind:'review'},origin)
  const showReviewUnit=(origin:HTMLElement,unitId:string)=>showPanel({kind:'review',unitId},origin)
  const showReviewKnowledge=(origin:HTMLElement,knowledgeId:string)=>showPanel({kind:'review',knowledgeId},origin)
  const createKind=!scope?'星系':scopeKind==='星系'?'行星':scopeKind==='行星'?'卫星':undefined
  const createLabel=createKind==='星系'?'新建星系':createKind==='行星'?'新建行星':'添加卫星'
  // Empty personal universes need one real, immediately visible creation entry.
  const firstCreate=browsing&&!query&&!scope&&bodies.length===0

  function noteList(group:'personal'|'ai',items:IndexedNote[],page:ReturnType<typeof listPage>,inbox=false){
    return <section className="v2rw-note-group" data-note-group={group} aria-label={t(inbox?'待整理 · AI 笔记':group==='ai'?'AI 笔记':'个人笔记')}>
      <h3>{t(inbox?'待整理 · AI 笔记':group==='ai'?'AI 笔记':'个人笔记')} <span>{items.length}</span></h3>
      {items.length?<ul className="v2rw-list">{items.slice(page.start,page.end).map(entry=>{
        const title=entry.title||t('无标题笔记'),ai=isAINote(entry),association=ai?readAssociation(entry):undefined
        return <li key={entry.id}><button type="button" className="v2rw-result" aria-label={title} data-note-id={entry.id} data-note-kind={ai?'ai':'personal'} data-note-mount={association?.mount}
          onClick={event=>showPanel({kind:'note',id:entry.id,hit:query?searchHits.get(entry.id):undefined},event.currentTarget)}>
          <span className="v2rw-directory-icon"><Icon type="note"/></span><span><span className="v2rw-item-title">{title}</span><small>{entry.source||t('未注明来源')}</small>
            {query&&searchHits.has(entry.id)&&<LibraryMatchSnippet hit={searchHits.get(entry.id)!}/>}
            {ai&&association&&<span className="v2rw-note-ai-status"><span className="v2rw-note-badge">{t('AI 笔记')}</span> <small>{mountLabel(association.mount,t)}{entry.metadata?.candidateTopic?' · '+t('候选主题')+'：'+entry.metadata.candidateTopic:''}</small></span>}
          </span><span aria-hidden="true">›</span>
        </button></li>
      })}</ul>:<p className="v2rw-caption">{t(inbox?'暂无未挂载 AI 笔记':group==='ai'?'暂无 AI 笔记':'暂无个人笔记')}</p>}
      {page.paginator}
    </section>
  }

  const knowledgeIndex=browsing&&<>
          <div className="v2rw-index-title"><h2>{t('知识索引')}</h2>{onOpenPlot&&<button type="button" className="v2rw-text-button" onClick={e=>showNavigation(e.currentTarget)}>导航与路径 <span aria-hidden="true">↗</span></button>}</div>
          <div className="v2rw-grid" aria-busy={deferred || undefined}>
            <section className="v2rw-card v2rw-directory" aria-labelledby="v2rw-scope-title">

              <div className="v2rw-section-heading">
                <div><h2 tabIndex={-1} ref={scopeHeading} id="v2rw-scope-title">{heading}</h2>
                  {query ? <p>{t('搜索范围：当前工作区')}</p> : scopeKind && <p>{t(scopeKind)}</p>}
                </div>
                <div className="v2rw-row">
                  {!firstCreate&&!query&&createKind&&<button type="button" className="v2rw-add-body" onClick={()=>onCreate(createKind,scope?.id??'')}>{t(createLabel)}</button>}
                  {!query&&scope&&<details className="v2rw-menu"><summary>{t('天体操作')}</summary><div className="v2rw-menu-items">
                    {onOpenGraph&&<button type="button" onClick={()=>onOpenGraph(scope)}>{t('知识关系图')}</button>}
                    {onOpenAnalysis&&<button type="button" onClick={()=>onOpenAnalysis(scope.id)}>候选分析与协作</button>}
                     {onOpenDomain&&<button type="button" onClick={()=>onOpenDomain(scope.id)}>{t('建星与建域审批')}</button>}
                     {onOpenApproval&&<button type="button" onClick={()=>onOpenApproval(scope.id)}>{t('关系与变更审批')}</button>}
                    {onOpenReclassification&&scopeKind!=='星系'&&scopeKind!=='卫星'&&<button type="button" data-testid="v2r-d4-open-planet" onClick={()=>onOpenReclassification({planetId:scope.id})}>重新归类与迁移</button>}
                    <button type="button" onClick={()=>onEditBody(scope)}>{t('编辑天体')}</button>
                  </div></details>}
                </div>
              </div>
              {!query && scope && scopeKind === '星系' && <ManagementStar key={scope.id} galaxy={scope} children={children} byId={byId} t={t} openRequest={starOpenRequest}/>}
              {deferred ? <p role="status">{t('正在查找…')}</p> : visibleBodies.length
                ? <ul className="v2rw-list" aria-label={t('下级天体')}>
                  {visibleBodies.slice(bodyPage.start, bodyPage.end).map(body => <li key={body.id}>
                    <button type="button" className="v2rw-result" aria-label={body.name} data-celestial-id={body.id} onClick={() => selectMapBody(body.id)}>
                      <span className="v2rw-directory-icon"><Icon type={body.kind==='星系'?'galaxy':'planet'}/></span>
                      <span><span className="v2rw-item-title">{body.name}</span><small>{t(classify(body, byId))}{query && byId.has(body.parent) ? ' · ' + byId.get(body.parent)?.name : ''}</small></span><span aria-hidden="true">›</span>
                    </button>
                  </li>)}
                </ul> : <div className="v2rw-empty">
                  <strong>{t(query ? '未找到匹配的天体' : scope ? '没有下级天体' : '尚未创建天体')}</strong>
                  {!query && !scope && <p>{t('你可以手动创建，也可以先与向导讨论。这里不会自动导入示例学科。')}</p>}
                </div>}
              {!deferred && bodyPage.paginator}
            </section>
            <section className="v2rw-card v2rw-directory" aria-labelledby="v2rw-notes-title">
              <div className="v2rw-section-heading">
                <div><h2 tabIndex={-1} id="v2rw-notes-title">{t(query ? '笔记搜索结果' : scope ? '该范围内的笔记' : '工作区笔记')}</h2>
                  {scope && !query && <p>{t('包含下级天体的关联笔记')}</p>}</div>
                <button type="button" className="v2rw-text-button" onClick={()=>onOpenNotes({bodyId:scope?.id,query:destination.query})}>{t('打开笔记档案')}</button>
              </div>
              {failed ? <div className="v2rw-empty">
                <p role="alert">{t('暂时无法读取当前工作区的笔记。')}</p><button type="button" onClick={()=>setRetry(n=>n+1)}>{t('重试读取笔记')}</button>
              </div> : deferred || !notes ? <p role="status">{t(deferred?'正在查找…':'正在读取…')}</p> : <>
                {!visibleNotes.length&&<p className="v2rw-empty">{t(query?'未找到匹配的笔记':scope?'该范围暂未关联笔记':'尚无笔记')}</p>}
                {noteList('personal',personalNotes,notePage)}
                {noteList('ai',aiNotes,aiNotePage)}
              </>}
            </section>
          </div>
  </>

  return <main className="v2rw" data-v2r-workbench data-workspace-view="learning" data-scope-id={scope?.id ?? ""} data-workbench-section={section} onKeyDown={e=>{if(e.key!=='Escape'||e.defaultPrevented||!(e.target instanceof HTMLElement))return;const details=e.target.closest<HTMLDetailsElement>('details[open]');if(details&&details.classList.contains('v2rw-menu')){e.preventDefault();e.stopPropagation();details.open=false;details.querySelector('summary')?.focus()}}}>
    <div className="v2rw-shell">
      <header className="v2rw-top">
        <div className="v2rw-brand">
          <span className="v2rw-wordmark"><Icon type="galaxy"/> 知穹 <small>COGNISPHERE</small></span>
          <h1>{t('知识工作台')}</h1>
          <p>{workspace.name}</p>
        </div>
        <nav hidden={!!panel} role="tablist" aria-label={t('工作台')} className="v2rw-main-nav" onKeyDown={e=>{
          const index=mainSections.findIndex(item=>item.id===section)
          const next=e.key==='ArrowRight'?mainSections[(index+1)%mainSections.length]:e.key==='ArrowLeft'?mainSections[(index+mainSections.length-1)%mainSections.length]:e.key==='Home'?mainSections[0]:e.key==='End'?mainSections.at(-1):undefined
          if(next){e.preventDefault();selectSection(next.id);document.getElementById('v2rw-tab-'+next.id)?.focus()}
        }}>
          {mainSections.map(item=><button key={item.id} type="button" role="tab" id={'v2rw-tab-'+item.id} aria-selected={section===item.id} aria-controls="v2rw-main-panel" tabIndex={section===item.id?0:-1} onClick={()=>selectSection(item.id)}><span aria-hidden="true" className={'r08-tab-icon r08-icon-'+item.id}/>{t(item.label)}</button>)}
        </nav>
        <div className="v2rw-row v2rw-global">
          {onOpenGuide&&panel?.kind!=='note' && <button type="button" className="v2rw-guide-button" onClick={onOpenGuide}><C6GuideBadge name={guideName} decorative/>{t('AI 向导')}</button>}
          {onOpenManagement && <button type="button" aria-label={t('管理')} onClick={onOpenManagement}>{t('设置')}</button>}
          <details className="v2rw-menu v2rw-global-menu"><summary>{t('更多')}</summary><div className="v2rw-menu-items">
            {headerActions}
            {props.compactAvailable&&workspaceId&&<a href={'/?'+new URLSearchParams({view:'compact',summaryWorkspace:workspaceId,summaryProfile:profileInstanceId??''})}>{language==='en'?'Compact workbench':'轻量工作台'}</a>}
            <button type="button" onClick={onExploreDemo}>{t('体验演示宇宙')}</button>
            <button type="button" onClick={()=>onOpenNotes({create:true,bodyId:scope?.id})}>{t('捕获想法')}</button>
            {onOpenSuggestions&&<button type="button" data-testid="v2r-d2-open-home" onClick={()=>onOpenSuggestions({tab:'scan'})}>{t('巡检与建议')}</button>}
            {onOpenAnalysis&&<button type="button" data-testid="v2r-open-analysis" onClick={()=>onOpenAnalysis()}>候选分析与协作</button>}
            {onOpenDomain&&<button type="button" data-testid="v2r-open-domain" onClick={()=>onOpenDomain()}>{t('建星与建域审批')}</button>}
            {onOpenApproval&&<button type="button" data-testid="v2r-open-changes" onClick={()=>onOpenApproval()}>{t('关系与变更审批')}</button>}
            <button type="button" onClick={onCloseWorkspace}>{t('关闭工作区')}</button>
          </div></details>
        </div>
      </header>
      <div hidden={!!panel} id="v2rw-main-panel" role="tabpanel" aria-labelledby={'v2rw-tab-'+section}>
        <div className="v2rw-page-heading">
          <div><div className="v2rw-kicker">{section==='core'?'COGNITION CORE':section==='learning'?'LEARNING DESK':'PERSONAL KNOWLEDGE UNIVERSE'}</div>
          <h2 ref={destinationHeading} tabIndex={-1}>{t(section==='core'?'认知核心':section==='learning'?'计划与回响':section==='knowledge'?'知识库':'我的知识宇宙')}</h2>
          <p>{t(section==='core'?'所有统计依据实际数据，不代表掌握比例。':section==='learning'?'从目标安排今天的任务，完成后提交成果。':section==='knowledge'?'按星系浏览，或在整个工作区搜索。':'选择星系查看知识，或从今天的任务开始。')}</p></div>
          <div className="v2rw-page-actions">
            <form role="search" onSubmit={event => {event.preventDefault(); search(destination.query.trim())}}>
              <label htmlFor="v2rw-search" className="v2rw-sr">{t('搜索知识、星系或天体')}</label>
              <div className="v2rw-row v2rw-search">
                <span className="v2rw-search-mark" aria-hidden="true"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.8"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg></span>
                <input autoComplete="off" ref={input} id="v2rw-search" type="search"
                  value={destination.query} maxLength={240} placeholder={t('名称、笔记原文或来源')}
                  onChange={event => search(event.currentTarget.value)}/>
                {destination.query && <button type="button" onClick={() => {search(''); input.current?.focus()}}>{t('清除搜索')}</button>}
              </div>
            </form>
            {section==='knowledge'&&workspaceId&&<a className="v2rw-text-button" href={'/?'+new URLSearchParams({view:'title-index',catalogWorkspace:workspaceId}).toString()}>按标题快速定位</a>}
            {section==='knowledge'&&<button type="button" className="v2rw-text-button" onClick={e=>showReview(e.currentTarget)}>{t('今日复习')}</button>}
            {firstCreate&&<button type="button" className="v2rw-primary v2rw-first-create" data-v2r-first-create onClick={()=>onCreate('星系','')}>{t('新建星系')} <span aria-hidden="true">＋</span></button>}
            {section==='knowledge'&&<button type="button" className="v2rw-capture"  onClick={() => onOpenNotes({create:true, bodyId:scope?.id})}>{t('捕获想法')}</button>}
          </div>
        </div>
        {section==='core'&&history.length>0&&<nav className="v2rw-row v2rw-trail" aria-label={t('天体导航')}>
          <button type="button" onClick={back}>{t('返回上一级')}</button>
        </nav>}
        {browsing&&<>
          {(history.length>0||scope||query)&&<nav className="v2rw-row v2rw-trail" aria-label={t('天体导航')}>
                {!!history.length && <button type="button" onClick={back}>{t('返回上一级')}</button>}
                {(scope || query) && <button type="button" onClick={() => navigate({...home,section:'knowledge'})}>{t('全宇宙')}</button>}
                {!query&&ancestors.map(item=><button key={item.id} type="button" onClick={()=>selectMapBody(item.id)}>{item.name}</button>)}
                <span aria-current="location">{query?t('搜索结果'):scope?.name}</span>
              </nav>}
          {section==='knowledge'&&<>
            {onOpenPlot&&<nav aria-label="知识视图" className="r08-views">
              {(['tree','network','list'] as const).map((view,i)=><button type="button" key={view} onClick={e=>openDesk(e.currentTarget,view)}>{['知识树','关系网络','列表'][i]}</button>)}
              <button type="button" onClick={e=>openDesk(e.currentTarget,'global')}>AI 拓展全局图</button>
              <button type="button" onClick={()=>{search('');requestMap(true)}}>星图 ↓</button>
            </nav>}
            {knowledgeIndex}
          </>}
          {section==='workbench'&&!query&&<>
            <GrowthEvent workspaceKey={JSON.stringify([workspace.path,workspaceId,profileInstanceId])} navigation={navData}/>
            {revival.event&&<ReviewRevivalFeedback event={revival.event} onDismiss={revival.dismiss}/>}
            <section className="r08-day" data-g3-recent-learning data-g3-source={learningSummary.state} aria-label={t('今日行动')}>
              <div><h2>{t('今日行动')}</h2>
                {today?<span>{t('待复习')} {today.reviewDueCount} {t('项')} · {t('今日计划')} {today.dailyPlan.total?today.dailyPlan.done+'/'+today.dailyPlan.total:t('暂无安排')}</span>:<span role="status">{t(learningSummary.state==='loading'?'正在读取学习记录…':'学习记录暂不可用')}</span>}
                {!!today?.dailyPlan.total&&<progress aria-label={t('今日计划')} max={today.dailyPlan.total} value={today.dailyPlan.done}/>}
              </div>
              {routeLink}
              {onOpenToday&&<button type="button" onClick={onOpenToday}>{t('计划与回响')}</button>}
              <button type="button" className="v2rw-primary" onClick={e=>showReview(e.currentTarget)}>{t('今日复习')} <span aria-hidden="true">→</span></button>
            </section>
          </>}
          {!query&&<div className={'v2rw-hero '+(section==='knowledge'?'v2rw-hero-knowledge':'g3-home-hero')}>
            <section id="r08-map" tabIndex={-1} className="v2rw-map-panel" aria-label={t('二维星图')}>
              <V2RMacroMap key={scope?.id??'core'} bodies={bodies} scopeId={scope?.id} selectedId={scope?.id} language={language}
                links={navData?.links} plots={navData?.plots} onSelect={selectMapBody} onCore={mapCore}
                onManagementStar={()=>requestStar(n=>n+1)}/>
              <div className="v2rw-map-actions">
                <button type="button" className="v2rw-map-explore" onClick={()=>scope?onOpenUniverse(scope.id):onOpenUniverse()}>{t(scope?'查看三维场景':'查看三维宇宙')} <span aria-hidden="true">↗</span></button>

                {section==='workbench'&&!firstCreate&&!scope&&<button type="button" className="v2rw-text-button" onClick={()=>onCreate('星系','')}>{t('新建星系')}</button>}
                <button type="button" className="v2rw-text-button" onClick={()=>{overview.refresh();learningOverview.refresh();refreshMastery(n=>n+1)}}>{t('刷新概览')}</button>
              </div>
            </section>
            <GrowthSummary navigation={activeNavigation} scopeIds={scope?descendants:undefined} scopeName={scope?.name} t={t}
              {...growthActions} onCore={mapCore} constructionAction={section==='workbench'?<ConstructionAction summary={learningSummary} actualPlot={constructionPlot} onOpenVerification={props.onOpenVerification} onReview={showReview} onReviewKnowledge={showReviewKnowledge} onRead={growthActions.onRead}/>:undefined}/>
          </div>}
          {!query&&<details key={detailIdentity} open={detailOpen} className="r08-fold"><summary onClick={e=>{e.preventDefault();setExpandedDetail(detailOpen?undefined:detailIdentity)}}>{section==='knowledge'?'知识分布与掌握情况':'近期学习成果、复习明细与资源'}</summary>
          {section==='workbench'&&<RecentLearning journalOnly summary={learningSummary} onReview={showReview}/>}
          <dl className="v2rw-metrics" aria-label={t('工作区概览')}>
            {metrics.map(({label,value,type}) => <div key={label}>
              <span className={'v2rw-icon v2rw-icon-' + type}><Icon type={type}/></span><dt>{t(label)}</dt><dd>{value}</dd>
            </div>)}
          </dl>
          {detailOpen&&section==='workbench'&&!query&&resourceOverview}
          {section==='workbench'&&!query&&<HomeBoards summary={learningSummary} onReview={showReview} onReviewUnit={showReviewUnit} onBrowse={browseKnowledge} onTarget={targetConstruction} onRead={growthActions.onRead} mastery={detailOpen?masteryOverview:<></>}/>}
          {detailOpen&&section==='knowledge'&&!query&&masteryOverview}</details>}
        </>}
        {section==='learning'&&<div className="v2rw-learning-view"><TodaySummary planner={overview.planner} review={learningSummary.state==='ready'?{state:'ready',data:{dueCount:learningSummary.data.learning.reviewDueCount}}:{state:learningSummary.state}} t={t} onReview={showReview} onPlan={onOpenToday}/>
          {onOpenPlot&&<section className="v2rw-card v2rw-learning-path"><div className="v2rw-kicker">LEARNING ROUTES</div><h2>学习路线</h2><p>{navData?navData.routes.filter(route=>route.scheduled).length+' 个已排程路线':t(overview.navigation.state==='unavailable'?'读取失败':'正在读取…')}</p> {routeLink}
            {onOpenToday&&<button type="button" onClick={onOpenToday}>管理目标与阶段</button>}</section>}
          {props.onOpenVerification&&<section className="v2rw-card r08-proof">
            <h2>核验与实践成果</h2>
            <p>提交成功只表示材料已收到。核验通过后，结果才会计入相应的学习记录。</p>
            <div className="v2rw-row">{props.projectEvidence}<span>先保存项目版本，再选择知识并申请独立核验。</span></div>
            <R08ProofPicker plots={navData?.plots} planets={navData?.planets} selected={proof?.id??''} onSelect={growthActions.select}/>
            <div className="v2rw-row">

              {props.onOpenAssessment&&<button type="button" disabled={!proof} onClick={()=>proof&&props.onOpenAssessment?.({knowledgeId:proof.knowledgeId,plotId:proof.id})}>查看结果与已有任务</button>}
              {!proof&&<button type="button" onClick={browseKnowledge}>去知识库定位</button>}
            </div>
            {proof&&learningSummary.state==='ready'&&learningSummary.data.target?.plotId===proof.id&&learningSummary.data.target.knowledgeId===proof.knowledgeId&&<ConstructionAction summary={learningSummary} actualPlot={proof} onOpenVerification={props.onOpenVerification} onReview={showReview} onReviewKnowledge={showReviewKnowledge} onRead={growthActions.onRead}/>}
          </section>}
        </div>}
        {section==='core'&&<div className="v2rw-core-view">
          <details className="r08-fold" data-g3-recent-learning data-g3-source={learningSummary.state}>
            <summary>近期学习成果</summary>
            <RecentLearning journalOnly summary={learningSummary} onReview={showReview}/>
          </details>
          <div className="v2rw-core-hero"  data-core-hero>
            <V2RMacroMap bodies={bodies} onSelect={selectMapBody} language={language} links={navData?.links} plots={navData?.plots}/>
            <GrowthSummary navigation={activeNavigation} t={t} {...growthActions} constructionAction={<ConstructionAction summary={learningSummary} actualPlot={constructionPlot} onOpenVerification={props.onOpenVerification} onReview={showReview} onReviewKnowledge={showReviewKnowledge} onRead={growthActions.onRead}/>}/>
          </div>
          <div className="v2rw-core-growth-row" data-core-growth-row>{resourceOverview??<CoreLedger navigation={activeNavigation} t={t} onHistory={origin=>showPanel({kind:'contributions'},origin)}/>}</div>
          <HomeBoards summary={learningSummary} onReview={showReview} onReviewUnit={showReviewUnit} onBrowse={browseKnowledge} onTarget={targetConstruction} onRead={growthActions.onRead} mastery={masteryOverview}/>
          <details className="v2rw-card g3-core-settings"><summary>{t('核心管理')}</summary><p>{t('从向导讨论知识，或记录一个待整理的想法。')}</p>
            {onOpenSuggestions&&<div data-core-inspection><h3>{t('巡检建议')}</h3><p>{t('检查待整理内容和关系，建议不会计入成长。')}</p><button type="button" data-testid="v2r-d2-open-core" onClick={()=>onOpenSuggestions({tab:'suggestions'})}>{t('查看建议')}</button></div>}
            {onOpenGuide&&<button type="button" onClick={onOpenGuide}>{t('提问与整理')}</button>}
            {onOpenTasks&&<button type="button" data-testid="v2r-c6-open-tasks-core" onClick={onOpenTasks}>统一任务记录</button>}
            {onOpenReclassification&&<button type="button" data-testid="v2r-d4-open-core" onClick={()=>onOpenReclassification({tab:'classification'})}>重新归类与迁移</button>}
            {onPlanetLifecycleApplied&&<Suspense fallback={<p role="status">{t('正在读取…')}</p>}>
              <PlanetLifecycle workspacePath={workspace.path} token={token} bodies={workspaceBodies}
                initialPlanetId={history.at(-1)?.scopeId} onApplied={onPlanetLifecycleApplied}/>
            </Suspense>}
          </details>
          <details className="v2rw-card v2rw-directory v2rw-core-inbox g3-core-settings" onToggle={e=>setInboxOpen(e.currentTarget.open)}><summary>待整理 AI 笔记</summary>{notes?noteList('ai',inboxAI,inboxPage,!!navData):<p>{t(failed?'读取失败':'正在读取…')}</p>}
          {!navData&&<p className="v2rw-caption">{t('挂载状态待确认')}</p>}</details></div>}
      </div>

      {navMounted&&onOpenPlot&&<div hidden={panel?.kind!=='navigation'} onKeyDown={onEscape}>
        <button type="button" onClick={closePanel}>返回知识工作台</button>
        <NavigationDesk request={deskRequest} path={workspace.path} token={token} workspaceId={workspaceId} profileInstanceId={profileInstanceId} revision={notesRevision} masteryRevision={masteryRevision}
          active={panel?.kind==='navigation'} globalGraphs={props.globalGraphs} onExpandGraph={props.onExpandGraph} onPreviewGlobalImport={props.onPreviewGlobalImport} openGlobalRequest={props.openGlobalRequest} openLearningRequest={props.openLearningRequest} onOpenAssessment={props.onOpenAssessment} notes={(notes??[]).map(n=>({id:n.id,title:n.title,source:n.source}))}
          onRead={(noteId,plotId)=>{navNoteOrigin.current={scroll:window.scrollY,element:document.activeElement instanceof HTMLElement?document.activeElement:null};setNavReturn(true);setReferenceHistory([]);setCold(false);setPanel({kind:'note',id:noteId,plotId})}}
          onLocate={onOpenPlot} onChanged={onSurfaceChanged}/>
      </div>}
      {panel?.kind === 'note' && <article className="v2rw-card v2rw-reader" aria-labelledby="v2rw-reader-title"
        data-v2r-reader data-entity-id={panel.id} data-knowledge-plot-context={panel.plotId} data-note-kind={note?(isAINote(note)?'ai':'personal'):undefined} data-note-mount={note&&isAINote(note)?readAssociation(note).mount:undefined} onKeyDown={onEscape}>
        <div className="v2rw-row">
          <button type="button" onClick={closePanel}>{referenceHistory.length?t('返回上一笔记'):navReturn?'返回导航与路径':cold?t('返回知识工作台'):t('返回笔记列表')}</button>
          {cold&&onOpenToday&&<button type="button" onClick={onOpenToday}>{t('今日安排')}</button>}
          {note && <button type="button" onClick={() => onOpenNotes({noteId:note.id,bodyId:scope?.id})}>{t('编辑笔记')}</button>}
          {note&&currentLibrary?.resolvedId===note.id&&onOpenRelationInspect&&<button type="button" data-testid="v2r-d3-open-note" onClick={()=>onOpenRelationInspect({noteId:currentLibrary.resolvedId,expectedVersion:currentLibrary.note.expected_version,plotId:panel.plotId})}>关系辨析</button>}
          {onOpenReaderGuide&&<button type="button" data-testid="v2r-c6-guide-reading" onClick={onOpenReaderGuide}><C6GuideBadge name={guideName} decorative/>AI 向导</button>}
        </div>
        <p>{t('阅读笔记')}</p>
        <h2 tabIndex={-1} ref={panelHeading} id="v2rw-reader-title">{note?.title || listedNote?.title || t('无标题笔记')}</h2>
        {note ? <>
          <p className="v2rw-source">{t('来源')} · {note.source || t('未注明来源')}</p>
          {isAINote(note)?<AINoteProvenance note={note} association={readAssociation(note)} plots={navData?.plots??[]} t={t}/>:<span className="v2rw-note-badge">{t('个人笔记')}</span>}
          <V2RNoteReader key={'reader:'+note.id} note={note} language={language} workspaceId={workspaceId} hideTitle hideMetadata match={matchForReader(panel.hit,currentLibrary?.note)} references={noteLinks} onReference={followReference} attachments={readerAttachments(workspace.path,currentLibrary)} onAttachment={downloadLocalAttachment}/>
          {stableNoteHref(workspaceId,note.id)&&<p><a data-stable-note-link href={stableNoteHref(workspaceId,note.id)} target="_blank" rel="noopener">稳定笔记链接</a>（可复制链接，在拥有权限的工作区打开）</p>}
          <LibraryPrivacyCard detail={currentLibrary} error={libraryError} onRetry={()=>refreshLibrary(n=>n+1)}/>
          <LibraryHistory key={'history:'+note.id} path={workspace.path} token={token} detail={currentLibrary} onRestored={()=>{refreshLibrary(value=>value+1);setRetry(value=>value+1);onSurfaceChanged?.()}}/>
          {currentLibrary&&<LibraryOwnership detail={currentLibrary} locate={onOpenPlot}/>}
          {onOpenPlot&&<LibraryDisclosure label="知识地块操作" defaultOpen><SurfaceNoteActions key={note.id} workspacePath={workspace.path} token={token} bodies={bodies}
            note={{id:note.id,title:note.title}} initialPlanetId={scope?.id??Array.from(note.projections)[0]}
            relatedNotes={(notes??[]).map(item=>({id:item.id,title:item.title}))} onLocate={onOpenPlot} onChanged={onSurfaceChanged}/>
            {onOpenReclassification&&<button type="button" data-testid="v2r-d4-open-note" onClick={()=>onOpenReclassification({noteId:note.id,plotId:panel.plotId,planetId:scopeKind==='行星'?scope?.id:undefined})}>重新归类与迁移</button>}
          </LibraryDisclosure>}
        </> : <p role={failed||!panel.id||libraryError||!!notes&&!listedNote?'alert':'status'}>{!panel.id?'笔记链接不属于当前工作区，或无法验证访问权限。':
          failed?'无法读取当前工作区的笔记。':!notes||listedNote&&!libraryError?'正在读取笔记…':libraryError?'无法确认原文或来源权限：'+libraryError:'笔记链接已失效，或目标已删除/不可访问。'}{listedNote&&libraryError&&<button type="button" onClick={()=>refreshLibrary(n=>n+1)}>重试读取原文</button>}</p>}
      </article>}
      {panel?.kind==='contributions'&&<section className="v2rw-card v2rw-reader" aria-labelledby="v2rw-contributions-title" onKeyDown={onEscape}>
        <button type="button" onClick={closePanel}>{t('返回认知核心')}</button>
        <h2 tabIndex={-1} ref={panelHeading} id="v2rw-contributions-title">{workspaceId?'成果与成长报告':t('历史贡献')}</h2>
        {workspaceId?<><E7GrowthReports access={growthAccess} scopeId={section==='core'?'universe':masteryScope?.id??'universe'} scopeName={section==='core'?undefined:masteryScope?.name} revision={growthRevision} galaxyNames={galaxyNames} {...growthActionProps}/><details><summary>原有历史贡献</summary><ContributionHistory key={workspace.path} path={workspace.path} t={t}/></details></>:<ContributionHistory key={workspace.path} path={workspace.path} t={t}/>}
      </section>}
      {panel?.kind === 'review' && <section className="v2rw-card v2rw-review" aria-labelledby="v2rw-review-title"
        data-v2r-reviews onKeyDown={onEscape}>
        <button type="button" onClick={closePanel}>{t('返回知识工作台')}</button>
        <h2 tabIndex={-1} ref={panelHeading} id="v2rw-review-title">{t('复习评估')}</h2>
        <Suspense fallback={<p role="status">{t('正在读取…')}</p>}>
          <E6ReviewPanel access={{path:workspace.path,token,workspaceId,profileInstanceId}} targetReviewUnitId={panel.unitId} knowledgeId={panel.knowledgeId} openQuestionIntent={panel.openQuestionIntent} revision={masteryRevision} onChanged={masteryChanged} onOpenKnowledge={target=>{const {reviewUnitId:_,...actual}=target;if(actual.knowledgeId||actual.taskId)props.onOpenAssessment?.(actual)}}/>
        </Suspense>
      </section>}
    </div>
  </main>
}
