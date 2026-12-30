import { Component, lazy, Suspense, useEffect, useRef, useState, type ReactNode } from 'react'
import { BodyEditor, type Body } from './BodyEditor'
import { CreateWorkspace, type Workspace } from './CreateWorkspace'
import { DisplayContext, useDisplay } from './Display'
import { OpenWorkspace } from './WorkspacePicker'
import { V2RWorkbench } from './V2RWorkbench'
import {readStableNoteLink,clearNoteLocation} from './StableNoteLink'
import type { C3EvidenceSource } from './C3EvidenceReader'
import type {D2MaintenanceTarget} from './D2MaintenanceClient'
import type {D3NoteTarget} from './D3NoteRelationsPanel'
import type {D4ReclassificationTarget} from './D4ReclassificationClient'
import {readNavigation,resolveHistoricalDestination} from './V2RNavigationClient'
import type { C3ApprovalProps } from './C3ApprovalFlow'
import type { C3NoteReview } from './Notes'
import type {C6GuideForm} from './C6GuideVisual'
import {V2RGuideLauncher} from './V2RGuideLauncher'
import type {AssessmentRouteTarget} from './E1AssessmentRoute'
import type {E3DiagnosisAction} from './E3ExamClient'
import type {VerificationTarget as ProjectVerificationTarget,CandidateTarget} from './E4ProjectPresentation'
import type {VerificationTarget} from './G3HomeOverview'
import {readKnowledgeMaps,type G3KnowledgeMapTarget} from './G3KnowledgeMapClient'
import type {GlobalGraphState} from './V2RNavigationDesk'
import {readC6Settings,type C6Settings,type C6TaskKind} from './C6MemoryClient'
import './v2r-app.css'
import './cognisphere-tokens.css'

const ProjectEvidence=lazy(()=>import('./E4ProjectPanel').then(module=>({default:module.E4ProjectPanel})))
const UniverseScene = lazy(() => import('./V2RUniverseScene'))
const LegacyApp = lazy(() => import('./LegacyApp'))
const Backup = lazy(() => import('./Backup').then(module => ({default:module.Backup})))
const Chat = lazy(() => import('./Chat').then(module => ({default:module.Chat})))
const Controls = lazy(() => import('./Controls').then(module => ({default:module.Controls})))
const Notes = lazy(() => import('./Notes').then(module => ({default:module.Notes})))
const E1Planner = lazy(() => import('./E1Planner').then(module => ({default:module.E1Planner})))
const E1AssessmentRoute=lazy(()=>import('./E1AssessmentRoute').then(m=>({default:m.E1AssessmentRoute})))
const PlanetGraph = lazy(() => import('./PlanetGraph').then(module => ({default:module.PlanetGraph})))
const D3NoteRelationsPanel=lazy(()=>import('./D3NoteRelationsPanel').then(m=>({default:m.D3NoteRelationsPanel})))
const D4ReclassificationPanel=lazy(()=>import('./D4ReclassificationPanel').then(m=>({default:m.D4ReclassificationPanel})))
const D2MaintenancePanel = lazy(() => import('./D2MaintenancePanel').then(module=>({default:module.D2MaintenancePanel})))
const C6MemoryFlow=lazy(()=>import('./C6MemoryFlow').then(module=>({default:module.C6MemoryFlow})))
const C5Flow = lazy(() => import('./C5Flow').then(module=>({default:module.C5Flow})))
const C4DomainFlow = lazy(() => import('./C4DomainFlow').then(module=>({default:module.C4DomainFlow})))
const C3ApprovalFlow = lazy(() => import('./C3ApprovalFlow').then(module=>({default:module.C3ApprovalFlow})))
const C3EvidenceReader = lazy(() => import('./C3EvidenceReader').then(module=>({default:module.C3EvidenceReader})))
const C3RelationPolicy = lazy(() => import('./C3RelationPolicy').then(module=>({default:module.C3RelationPolicy})))
const Sharing = lazy(() => import('./Sharing').then(module => ({default:module.Sharing})))
const G3VerificationRoute=lazy(()=>import('./G3VerificationRoute').then(module=>({default:module.G3VerificationRoute})))
const G3KnowledgeMapPanel=lazy(()=>import('./G3KnowledgeMapPanel').then(module=>({default:module.G3KnowledgeMapPanel})))

export type Session = { features?:{compactWorkbench?:number;managedIndex?:number;managedBulkCapture?:number;managedBulkPublish?:number;celestialTags?:number;publicTagExport?:number;publicTagImport?:number}, bodies?: Body[], token: string, workspace: Workspace | null, workspaceId?:string, profileInstanceId?:string }
type NoteTarget = { noteId?: string, bodyId?: string, query?: string, create?: boolean,read?:boolean }
type ApprovalTarget=Pick<C3ApprovalProps,'proposalId'|'relationId'|'initialBodyId'|'initialDraft'|'initialRelationAction'|'initialTab'|'initialChangeId'>
type GraphPanel={kind:'graph';id:string}
type NotesPanel={kind:'notes';target?:NoteTarget;id:number}
type AnalysisTarget={scopeId?:string;skillId?:string;skillVersion?:number;taskId?:string;resumeTaskId?:string;candidateId?:string;initialPrompt?:string;initialMode?:'chapters'|'analogy'|'planning';initialBodyId?:string}
type MemoryPanel={kind:'memory';initialTab:'tasks'|'memory'|'settings';scopeId?:string;returnTo?:{kind:'guide'|'manage'}}
type AnalysisPanel={kind:'analysis';target:AnalysisTarget;returnTo?:{kind:'guide'|'manage'}|MemoryPanel}
type RelationInspectPanel={kind:'relation-inspect';target:D3NoteTarget;returnTo?:NotesPanel}
type ReclassificationPanel={kind:'reclassification';target?:D4ReclassificationTarget;returnTo?:NotesPanel|{kind:'manage'}}
type SuggestionsPanel={kind:'suggestions';target?:D2MaintenanceTarget;returnTo?:MemoryPanel|GraphPanel|RelationInspectPanel|{kind:'guide'|'manage'}}
type ApprovalPanel={kind:'approval';target:ApprovalTarget;returnTo?:GraphPanel|NotesPanel|AnalysisPanel|MemoryPanel|SuggestionsPanel|RelationInspectPanel|{kind:'guide'}}
type DomainTarget={proposalId?:string;initialMode?:'planet'|'domain'|'material'|'public';initialBodyId?:string;initialTitle?:string}
type KnowledgeMapPanel={kind:'knowledge-map';target?:G3KnowledgeMapTarget;returnTo?:{kind:'guide'}}
type GuidePanel={kind:'guide';returnTo?:KnowledgeMapPanel|{kind:'verification';target:VerificationTarget}}
type AssessmentTarget=AssessmentRouteTarget
type AssessmentPanel={kind:'assessment';target:AssessmentTarget;returnTo?:{kind:'today'}|{kind:'guide'}|{kind:'manage'}|AssessmentPanel|NotesPanel}
type DomainPanel={kind:'domain';target:DomainTarget;returnTo?:KnowledgeMapPanel|AnalysisPanel|MemoryPanel|NotesPanel|AssessmentPanel|{kind:'guide'|'manage'|'today'}}
type Panel = MemoryPanel | AnalysisPanel | DomainPanel | NotesPanel | SuggestionsPanel | RelationInspectPanel | ReclassificationPanel | {kind:'evidence';noteId:string;source?:C3EvidenceSource;returnTo:ApprovalPanel|DomainPanel|AnalysisPanel|MemoryPanel|SuggestionsPanel|RelationInspectPanel} | GraphPanel | ApprovalPanel | {kind:'verification';target:VerificationTarget} | AssessmentPanel | KnowledgeMapPanel | GuidePanel | {kind:'manage'|'today'}
type Viewer =
  | {kind:'personal',focusId?:string,plotId?:string,historyId?:string,historyDestination?:boolean}
  | {kind:'demo'|'compare',bodies:Body[],focusId?:string}
  | {kind:'classic'}
  | {kind:'compat'}
type Creation = '星系'|'行星'|'卫星'

const DEMO: Body[] = [
  {id:'demo-optics',name:'光学星系',kind:'星系',parent:'',x:50,y:50,color:'#88ccff'},
  {id:'demo-refraction',name:'光的折射',kind:'天体',celestial:'行星',parent:'demo-optics',x:25,y:37,color:'#62c7ff'},
  {id:'demo-prism',name:'三棱镜',kind:'天体',celestial:'行星',parent:'demo-optics',x:69,y:27,color:'#e9ae78'},
  {id:'demo-spectrum',name:'可见光谱',kind:'天体',celestial:'行星',parent:'demo-optics',x:72,y:73,color:'#ec7962'},
]

class LoadBoundary extends Component<{children:ReactNode,fallback:ReactNode},{failed:boolean}>{
  state={failed:false}
  static getDerivedStateFromError(){return {failed:true}}
  render(){return this.state.failed?this.props.fallback:this.props.children}
}

function returnFocus(element: HTMLElement|null) {
  requestAnimationFrame(() => {
    if (element?.isConnected && !element.closest('[hidden]')) element.focus({preventScroll:true})
  })
}

export function App({session}:{session?:Session}) {
  const [workspace,setWorkspace]=useState(session?.workspace ?? null)
  const [workspaceId,setWorkspaceId]=useState(session?.workspaceId)
  const [profileInstanceId,setProfileInstanceId]=useState(session?.profileInstanceId)
  // Local UI epoch for every actual workspace activation, including A→B→A.
  // The server-issued backup consent independently binds the authoritative epoch.
  const backupActivationRef=useRef(0)
  const [backupActivation,setBackupActivation]=useState(0)
  function beginWorkspaceActivation(){const next=++backupActivationRef.current;setBackupActivation(next);return next}
  const instanceScope=workspace?JSON.stringify([workspace.path,workspaceId??'',profileInstanceId??workspaceId??'']):'entry'
  const {t,panel:display,lang}=useDisplay(instanceScope)
  const [coldLink,setColdLink]=useState(()=>readStableNoteLink(window.location.search))
  const coldNote=coldLink.present?(coldLink.link?.workspaceId===workspaceId&&coldLink.link?coldLink.link.noteId:null):undefined
  const [bodies,setBodies]=useState(session?.bodies ?? [])
  const [choosing,choose]=useState(false)
  const [creating,create]=useState(false)
  const [staticOpened,openStatic]=useState(false)
  const [viewer,view]=useState<Viewer>()
  const [panel,show]=useState<Panel>()
  const [body,edit]=useState<Body>()
  const [approvalPolicyRevision,bumpApprovalPolicy]=useState(0)
  const [analysisNoteError,setAnalysisNoteError]=useState('')
  const [persona,setPersona]=useState<C6Settings>()
  const [guideForm,setGuideForm]=useState<C6GuideForm>('icon')
  const [guideContext,setGuideContext]=useState<'workbench'|'star-map'|'reading'>('workbench')
  const [viewerGuide,setViewerGuide]=useState(false)
  const [mapScope,setMapScope]=useState<{identity:string;id:string}>()
  const [mapSnapshot,setMapSnapshot]=useState<{key:string;value:GlobalGraphState}>()
  const [mapRefresh,reloadMap]=useState(0)
  const [globalGraphRequest,setGlobalGraphRequest]=useState<{graphId:string;serial:number}>()
  const graphRequestSerial=useRef(0)
  const [learningRequest,setLearningRequest]=useState<{goalId:string;serial:number}>()
  const learningSerial=useRef(0),assessmentOrigin=useRef<HTMLElement|null>(null)
  const mapOrigin=useRef<HTMLElement|null>(null),mapSettingsOrigin=useRef<HTMLElement|null>(null)
  const beforeViewerGuide=useRef<Panel|undefined>(undefined)
  const [conversationRequest,setConversationRequest]=useState<{id:string;serial:number}>()
  const conversationSerial=useRef(0)
  const currentInstance=useRef(instanceScope)
  currentInstance.current=instanceScope
  const approval=panel?.kind==='approval'?panel:panel?.kind==='evidence'&&panel.returnTo.kind==='approval'?panel.returnTo:undefined
  const domain=panel?.kind==='domain'?panel:panel?.kind==='evidence'&&panel.returnTo.kind==='domain'?panel.returnTo:undefined
  const nestedParent=approval?.returnTo??domain?.returnTo
  const knowledgeMap=panel?.kind==='knowledge-map'?panel:panel?.kind==='guide'&&panel.returnTo?.kind==='knowledge-map'?panel.returnTo:nestedParent?.kind==='knowledge-map'?nestedParent:undefined
  const suggestions=panel?.kind==='suggestions'?panel:panel?.kind==='evidence'&&panel.returnTo.kind==='suggestions'?panel.returnTo:nestedParent?.kind==='suggestions'?nestedParent:undefined
  const relationInspect=panel?.kind==='relation-inspect'?panel:panel?.kind==='evidence'&&panel.returnTo.kind==='relation-inspect'?panel.returnTo:nestedParent?.kind==='relation-inspect'?nestedParent:suggestions?.returnTo?.kind==='relation-inspect'?suggestions.returnTo:undefined
  const analysis=panel?.kind==='analysis'?panel:panel?.kind==='evidence'&&panel.returnTo.kind==='analysis'?panel.returnTo:nestedParent?.kind==='analysis'?nestedParent:undefined
  const memory=panel?.kind==='memory'?panel:panel?.kind==='evidence'&&panel.returnTo.kind==='memory'?panel.returnTo:nestedParent?.kind==='memory'?nestedParent:analysis?.returnTo?.kind==='memory'?analysis.returnTo:suggestions?.returnTo?.kind==='memory'?suggestions.returnTo:undefined
  const openGraph=panel?.kind==='graph'?panel:approval?.returnTo?.kind==='graph'?approval.returnTo:suggestions?.returnTo?.kind==='graph'?suggestions.returnTo:undefined
  const [settingsRequest,settings]=useState(0)
  const [guideLoaded,loadGuide]=useState(false)
  const [notesRevision,reloadNotes]=useState(0)
  const [dashboardRevision,reloadDashboard]=useState(0)
  const [memoryReturnRevision,refreshMemoryReturn]=useState(0)
  const [locateId,locate]=useState<string>()
  const [locateRevision,requestLocate]=useState(0)
  const [panelHost,mountPanel]=useState<HTMLElement|null>(null)
  const origin=useRef<HTMLElement|null>(null)
  const editOrigin=useRef<HTMLElement|null>(null)
  const drawerOrigin=useRef<HTMLElement|null>(null)
  const approvalOrigin=useRef<HTMLElement|null>(null)
  const suggestionOrigin=useRef<HTMLElement|null>(null)
  const relationInspectOrigin=useRef<HTMLElement|null>(null)
  const reclassificationOrigin=useRef<HTMLElement|null>(null)
  const historyRequest=useRef<AbortController|undefined>(undefined)
  const [historyError,setHistoryError]=useState('')
  const domainOrigin=useRef<HTMLElement|null>(null)
  const analysisOrigin=useRef<HTMLElement|null>(null)
  const memoryOrigin=useRef<HTMLElement|null>(null)
  const memoryTaskReturn=useRef<{element:HTMLElement|null;scroll:number}>({element:null,scroll:0})
  const viewerGuideOrigin=useRef<HTMLElement|null>(null)
  const evidenceOrigin=useRef<{element:HTMLElement|null;scroll:number}>({element:null,scroll:0})
  const sceneHeading=useRef<HTMLHeadingElement>(null)
  const drawerHeading=useRef<HTMLHeadingElement>(null)
  const requestId=useRef(0)
  const token=session?.token
  const isPersonal=!!(workspace && token)
  const currentMapScope=mapScope?.identity===instanceScope?mapScope.id:undefined
  const mapKey=JSON.stringify([instanceScope,token,currentMapScope,mapRefresh,dashboardRevision,approvalPolicyRevision,notesRevision])
  const globalGraphs:GlobalGraphState=!currentMapScope?{status:'unconfigured'}:mapSnapshot?.key===mapKey?mapSnapshot.value:{status:'loading'}
  useEffect(()=>{
    if(!workspace||!token||!currentMapScope)return
    const controller=new AbortController()
    void readKnowledgeMaps(workspace.path,token,currentMapScope,controller.signal).then(graphs=>{if(!controller.signal.aborted)setMapSnapshot({key:mapKey,value:{status:'ready',graphs}})}).catch(()=>{if(!controller.signal.aborted)setMapSnapshot({key:mapKey,value:{status:'error'}})})
    return()=>controller.abort()
  },[mapKey])
  useEffect(()=>{if(!currentMapScope)return;const refresh=()=>{if(document.visibilityState!=='hidden')reloadMap(n=>n+1)};const timer=window.setInterval(refresh,30000);window.addEventListener('focus',refresh);document.addEventListener('visibilitychange',refresh);return()=>{window.clearInterval(timer);window.removeEventListener('focus',refresh);document.removeEventListener('visibilitychange',refresh)}},[currentMapScope,instanceScope])
  function remember(ref:{current:HTMLElement|null}) {
    ref.current=document.activeElement instanceof HTMLElement?document.activeElement:null
  }
  function openViewer(next:Viewer) {
    remember(origin)
    // Opening a scene is an explicit navigation away from the floating guide, not a loss of its saved conversation.
    if(panel?.kind==='guide'&&!viewerGuide)show(undefined)
    view(next)
  }
  function openGuide3D(){
    if(viewer||panel?.kind!=='guide'||!workspace||!token)return
    openViewer({kind:'personal'})
    // The guide closes on scene entry. Return focus to its original launcher,
    // not the now-hidden inline navigation link, when the scene is dismissed.
    if(drawerOrigin.current)origin.current=drawerOrigin.current
  }
  function closeViewer() {view(undefined);setViewerGuide(false);setGuideForm('icon');reloadDashboard(n=>n+1);returnFocus(origin.current)}
  function closeColdNote(){
    setColdLink({present:false})
    window.history.replaceState(null,'',clearNoteLocation(window.location.href))
  }
  function openPanel(next:Panel) {
    if(!panel&&!viewerGuide) remember(drawerOrigin)
    if(next.kind==='guide') loadGuide(true)
    show(next)
  }
  function openGuide(context:'workbench'|'star-map'|'reading'='workbench'){
    setGuideContext(context)
    if(viewer?.kind==='personal'){beforeViewerGuide.current=panel;remember(viewerGuideOrigin);setViewerGuide(true);setGuideForm('icon')}
    openPanel({kind:'guide'})
  }
  function openSuggestions(target?:D2MaintenanceTarget){
    const returnTo:SuggestionsPanel['returnTo']=panel?.kind==='guide'||panel?.kind==='manage'?{kind:panel.kind}:panel?.kind==='memory'||panel?.kind==='graph'||panel?.kind==='relation-inspect'?panel:undefined
    if(returnTo)remember(suggestionOrigin)
    if(returnTo?.kind==='memory')rememberMemoryTask()
    if(viewer?.kind==='personal'&&!viewerGuide){
      beforeViewerGuide.current=panel;remember(viewerGuideOrigin);setViewerGuide(true);setGuideContext('star-map')
    }
    openPanel({kind:'suggestions',target,returnTo})
  }
  function openRelationInspect(target:D3NoteTarget){
    if(!target.noteId)return
    const returnTo:NotesPanel|undefined=panel?.kind==='notes'?{...panel,id:++requestId.current,target:{...panel.target,noteId:target.noteId,read:true}}:undefined
    if(returnTo)remember(relationInspectOrigin)
    if(viewer?.kind==='personal'&&!viewerGuide){
      beforeViewerGuide.current=panel;remember(viewerGuideOrigin);setViewerGuide(true);setGuideContext('reading')
    }
    openPanel({kind:'relation-inspect',target,returnTo})
  }
  function openRelationReference(noteId:string){
    if(panel?.kind!=='relation-inspect'||!noteId)return
    evidenceOrigin.current={element:document.activeElement instanceof HTMLElement?document.activeElement:null,scroll:panelHost?.scrollTop??0}
    show({kind:'evidence',noteId,returnTo:panel})
    requestAnimationFrame(()=>{if(panelHost)panelHost.scrollTop=0})
  }
  function openReclassification(target?:D4ReclassificationTarget){
    historyRequest.current?.abort();setHistoryError('')
    const returnTo=panel?.kind==='notes'?{...panel,id:++requestId.current,target:{...panel.target,...(target?.noteId?{noteId:target.noteId,read:true}:{})}}:panel?.kind==='manage'?{kind:'manage' as const}:undefined
    if(returnTo)remember(reclassificationOrigin)
    openPanel({kind:'reclassification',target,returnTo})
  }
  async function locateMigrationHistory(historyId:string,target:'origin'|'current'){
    if(!workspace||!token||panel?.kind!=='reclassification')return
    historyRequest.current?.abort();setHistoryError('')
    const controller=new AbortController();historyRequest.current=controller
    try{
      const snapshot=await readNavigation(workspace.path,controller.signal)
      if(controller.signal.aborted||currentInstance.current!==instanceScope)return
      const resolved=snapshot.workspaceId===workspaceId?resolveHistoricalDestination(snapshot,historyId,target):undefined
      if(!resolved){setHistoryError('历史地址或当前归属已发生变化，请重新读取。');return}
      openViewer({kind:'personal',focusId:resolved.targetPlanetId,plotId:resolved.targetPlotId,historyId:target==='origin'?historyId:undefined,historyDestination:target==='current'})
    }catch{if(!controller.signal.aborted)setHistoryError('无法读取当前历史地址，请重试。')}
  }
  function openSuggestionEvidence(noteId:string,source:C3EvidenceSource){
    if(panel?.kind!=='suggestions'||!noteId||!source?.version||!Number.isInteger(source.offset)||source.offset<0||!Number.isInteger(source.length)||source.length<1)return
    evidenceOrigin.current={element:document.activeElement instanceof HTMLElement?document.activeElement:null,scroll:panelHost?.scrollTop??0}
    show({kind:'evidence',noteId,source,returnTo:panel})
    requestAnimationFrame(()=>{if(panelHost)panelHost.scrollTop=0})
  }
  function openMemory(initialTab:MemoryPanel['initialTab']='tasks',scopeId?:string){
    const returnTo:MemoryPanel['returnTo']=panel?.kind==='guide'||panel?.kind==='manage'?{kind:panel.kind}:undefined
    if(returnTo)remember(memoryOrigin)
    openPanel({kind:'memory',initialTab,scopeId,returnTo})
  }
  function openKnowledgeMap(target:G3KnowledgeMapTarget={}){
    const returnTo:KnowledgeMapPanel['returnTo']=panel?.kind==='guide'?{kind:'guide'}:undefined
    if(returnTo)remember(mapOrigin)
    if(viewer?.kind==='personal'&&!viewerGuide){beforeViewerGuide.current=panel;remember(viewerGuideOrigin);setViewerGuide(true);setGuideContext('star-map')}
    openPanel({kind:'knowledge-map',target:{...(currentMapScope?{scopeId:currentMapScope}:{}),...target},returnTo})
  }
  function mapScopeChanged(scopeId?:string){setMapScope(scopeId?{identity:instanceScope,id:scopeId}:undefined);reloadMap(n=>n+1)}
  function expandGlobal(graphId?:string,focus?:string[]){
    const graph=globalGraphs.status==='ready'?globalGraphs.graphs?.find(item=>item.id===graphId):undefined
    if(graphId&&!graph){reloadMap(n=>n+1);return}
    openKnowledgeMap(graph?{graphId:graph.id,version:graph.version,focus}: {})
  }
  function previewGlobalImport(graphId:string,version:number,selected:string[]){
    const graph=globalGraphs.status==='ready'?globalGraphs.graphs?.find(item=>item.id===graphId&&item.version===version):undefined
    if(!graph||!selected.length||!selected.every(id=>graph.nodes.some(n=>n.id===id))){reloadMap(n=>n+1);return}
    openKnowledgeMap({graphId,version,selected})
  }
  function openGlobalGraph(graphId:string){
    if(!graphId)return;setGlobalGraphRequest({graphId,serial:++graphRequestSerial.current});if(viewer){view(undefined);setViewerGuide(false);setGuideForm('icon');setGuideContext('workbench')}show(undefined);reloadMap(n=>n+1)
  }
  function mapAISettings(){if(panel?.kind!=='knowledge-map')return;remember(mapSettingsOrigin);settings(n=>n+1);openPanel({kind:'guide',returnTo:panel})}
  function verificationAISettings(){if(panel?.kind!=='verification')return;remember(mapSettingsOrigin);settings(n=>n+1);openPanel({kind:'guide',returnTo:panel})}
  function openLearningRoute(goalId:string){
    if(!goalId)return
    if(viewer){view(undefined);setViewerGuide(false);setGuideForm('icon');setGuideContext('workbench')}show(undefined);reloadDashboard(n=>n+1);setLearningRequest({goalId,serial:++learningSerial.current})
  }
  function openAssessment(target:AssessmentTarget){
    if(target.plotId&&target.knowledgeId&&target.noteId&&!target.reviewUnitId&&!target.reviewKnowledgeId&&!target.reviewQueue&&!target.goalId){
      openVerification({plotId:target.plotId,knowledgeId:target.knowledgeId,noteId:target.noteId,taskId:target.taskId});return
    }
    if(!target.knowledgeId&&!target.taskId&&!target.reviewUnitId&&!target.reviewKnowledgeId&&!target.reviewQueue)return
    const returnTo=panel?.kind==='today'?{kind:'today' as const}:panel?.kind==='guide'?{kind:'guide' as const}:panel?.kind==='manage'?{kind:'manage' as const}:undefined
    if(returnTo)remember(assessmentOrigin)
    openPanel({kind:'assessment',target,returnTo})
  }
  function openSceneMasteryAssessment(target:AssessmentTarget){
    if(viewer?.kind!=='personal'||!target.knowledgeId||!target.plotId)return
    if(!viewerGuide){beforeViewerGuide.current=panel;remember(viewerGuideOrigin);setViewerGuide(true);setGuideContext('star-map')}
    if(target.noteId&&!target.reviewUnitId&&!target.reviewKnowledgeId&&!target.reviewQueue){
      openVerification({plotId:target.plotId,knowledgeId:target.knowledgeId,noteId:target.noteId,taskId:target.taskId});return
    }
    openPanel({kind:'assessment',target})
  }
  function openProjectVerification(target:ProjectVerificationTarget){
    // The project owns a persistent actual task ID; E1/E3 performs the
    // same fresh workspace/criterion check and owns every assessment turn.
    if(!target.taskId)return
    if(panel?.kind==='assessment'){openResourceAssessment(target);return}
    const returnTo=panel?.kind==='notes'?panel:panel?.kind==='today'?{kind:'today' as const}:panel?.kind==='guide'?{kind:'guide' as const}:undefined
    if(returnTo)remember(assessmentOrigin)
    openPanel({kind:'assessment',target,returnTo})
  }
  function openProjectCandidate(candidate:CandidateTarget){
    // This is a user-initiated manual C4 preview only, not an existing
    // proposal or automatic knowledge write. E4 separately attaches the
    // actual resulting knowledge ID after explicit C4 approval.
    if(!candidate.projectId||!candidate.itemId||!candidate.title.trim())return
    const returnTo=panel?.kind==='notes'||panel?.kind==='assessment'?panel:panel?.kind==='today'?{kind:'today' as const}:undefined
    if(returnTo)remember(domainOrigin)
    openPanel({kind:'domain',target:{initialMode:'domain',initialTitle:candidate.title,...(candidate.planetId?{initialBodyId:candidate.planetId}:{})},returnTo})
  }
  function openExamDiagnosis(action:E3DiagnosisAction){
    if(!action.goalId&&!action.knowledgeIds.length&&!action.unitIds.length)return
    const returnTo=panel?.kind==='today'?{kind:'today' as const}:panel?.kind==='notes'?panel:panel?.kind==='assessment'?panel:undefined
    if(returnTo)remember(assessmentOrigin)
    openPanel({kind:'assessment',target:{diagnosis:action},returnTo})
  }
  function openResourceAssessment(target:AssessmentTarget){
    if(panel?.kind!=='assessment'||(!target.knowledgeId&&!target.taskId&&!target.reviewUnitId&&!target.reviewKnowledgeId&&!target.reviewQueue))return
    const sameKnowledge=!!target.knowledgeId&&target.knowledgeId===panel.target.knowledgeId
    if(sameKnowledge&&target.taskId===panel.target.taskId&&target.criterionIndex===panel.target.criterionIndex&&target.reviewUnitId===panel.target.reviewUnitId&&target.reviewKnowledgeId===panel.target.reviewKnowledgeId&&target.reviewQueue===panel.target.reviewQueue){returnFocus(drawerHeading.current);return}
    const next:AssessmentTarget={...target,...(sameKnowledge&&panel.target.goalId?{goalId:panel.target.goalId}:{}),...(sameKnowledge&&panel.target.plotId?{plotId:panel.target.plotId}:{})}
    openPanel({kind:'assessment',target:next,returnTo:panel})
  }
  function keepTodayMounted(){let current=panel;while(current?.kind==='assessment')current=current.returnTo;return current?.kind==='today'}
  function openVerification(target:VerificationTarget){
    if(!target.plotId||!target.knowledgeId||!target.noteId)return
    openPanel({kind:'verification',target})
  }
  function openRecordedConversation(id:string){
    setConversationRequest({id,serial:++conversationSerial.current});reloadDashboard(n=>n+1);openPanel({kind:'guide'})
  }
  function rememberMemoryTask(){
    if(panel?.kind!=='memory')return
    memoryTaskReturn.current={element:document.activeElement instanceof HTMLElement?document.activeElement:null,scroll:panelHost?.scrollTop??0}
  }
  function returnMemoryTask(next:MemoryPanel,saved=memoryTaskReturn.current){
    show(next);refreshMemoryReturn(n=>n+1)
    requestAnimationFrame(()=>{
      if(!panelHost||!panelHost.isConnected)return
      panelHost.scrollTop=saved.scroll
      const previous=saved.element
      const eligible=previous?.isConnected&&!previous.closest('[hidden]')&&!(previous instanceof HTMLButtonElement&&previous.disabled)
      const fallback=panelHost.querySelector<HTMLElement>('[data-c6-task-heading]')??drawerHeading.current
      ;(eligible?previous:fallback)?.focus({preventScroll:true})
    })
  }
  function reopenTask(kind:C6TaskKind,id:string,resume?:boolean){
    if(kind==='maintenance')return
    rememberMemoryTask()
    if(kind==='approval')openApproval({proposalId:id})
    else if(kind==='domain')openDomain({proposalId:id})
    else openAnalysis(resume?{resumeTaskId:id}:{taskId:id})
  }
  function closePanel(){
    if(panel?.kind==='assessment'&&panel.returnTo){show(panel.returnTo);reloadDashboard(n=>n+1);returnFocus(panel.returnTo.kind==='assessment'?drawerHeading.current:assessmentOrigin.current);return}
    if(panel?.kind==='guide'&&panel.returnTo){show(panel.returnTo);returnFocus(mapSettingsOrigin.current);return}
    if(panel?.kind==='knowledge-map'&&panel.returnTo){show(panel.returnTo);returnFocus(mapOrigin.current);return}
    if(panel?.kind==='evidence'){
      const saved=evidenceOrigin.current
      if(panel.returnTo.kind==='memory'){returnMemoryTask(panel.returnTo,saved);return}
      show(panel.returnTo)
      requestAnimationFrame(()=>{if(panelHost)panelHost.scrollTop=saved.scroll})
      returnFocus(saved.element)
      return
    }
    if(panel?.kind==='relation-inspect'&&panel.returnTo){show(panel.returnTo);returnFocus(relationInspectOrigin.current);return}
    if(panel?.kind==='reclassification'){
      historyRequest.current?.abort()
      if(panel.returnTo){show(panel.returnTo);returnFocus(reclassificationOrigin.current);return}
    }
    if(panel?.kind==='suggestions'&&panel.returnTo){
      if(panel.returnTo.kind==='memory'){returnMemoryTask(panel.returnTo);return}
      show(panel.returnTo);returnFocus(suggestionOrigin.current);return
    }
    if(panel?.kind==='memory'&&panel.returnTo){show(panel.returnTo);reloadDashboard(n=>n+1);returnFocus(memoryOrigin.current);return}
    if(panel?.kind==='analysis'&&panel.returnTo){
      if(panel.returnTo.kind==='memory'){returnMemoryTask(panel.returnTo);return}
      show(panel.returnTo);returnFocus(analysisOrigin.current);return
    }
    if(panel?.kind==='domain'&&panel.returnTo){
      if(panel.returnTo.kind==='memory'){returnMemoryTask(panel.returnTo);return}
      show(panel.returnTo)
      returnFocus(domainOrigin.current)
      return
    }
    if(panel?.kind==='approval'&&panel.returnTo){
      if(panel.returnTo.kind==='memory'){returnMemoryTask(panel.returnTo);return}
      show(panel.returnTo)
      returnFocus(approvalOrigin.current)
      return
    }
    if(viewerGuide){show(beforeViewerGuide.current);setViewerGuide(false);setGuideForm('icon');returnFocus(viewerGuideOrigin.current);return}
    show(undefined)
    reloadDashboard(n=>n+1)
    returnFocus(drawerOrigin.current)
  }
  function approvalGalaxy(id?:string){
    const seen=new Set<string>()
    let body=bodies.find(item=>item.id===id)
    while(body&&!seen.has(body.id)){
      if(body.kind==='星系')return body.id
      seen.add(body.id)
      body=bodies.find(item=>item.id===body?.parent)
    }
  }
  function openApproval(target:ApprovalTarget={}){
    const returnTo=panel?.kind==='guide'?{kind:'guide' as const}:panel?.kind==='graph'||panel?.kind==='analysis'||panel?.kind==='memory'||panel?.kind==='suggestions'||panel?.kind==='relation-inspect'?panel:undefined
    if(returnTo) remember(approvalOrigin)
    openPanel({kind:'approval',target,returnTo})
  }
  function openDomain(target:DomainTarget={}){
    const returnTo:DomainPanel['returnTo']=panel?.kind==='guide'||panel?.kind==='manage'?{kind:panel.kind}:panel?.kind==='analysis'||panel?.kind==='memory'||panel?.kind==='knowledge-map'?panel:undefined
    if(returnTo)remember(domainOrigin)
    openPanel({kind:'domain',target,returnTo})
  }
  function openAnalysis(target:AnalysisTarget={}){
    setAnalysisNoteError('')
    const returnTo:AnalysisPanel['returnTo']=panel?.kind==='guide'||panel?.kind==='manage'?{kind:panel.kind}:panel?.kind==='memory'?panel:undefined
    if(returnTo)remember(analysisOrigin)
    openPanel({kind:'analysis',target,returnTo})
  }
  function openAnalysisNote(noteId:string,anchor?:{version?:string;offset?:number;length?:number;excerpt?:string}){
    if(panel?.kind!=='analysis'||!noteId)return
    if(anchor&&(typeof anchor.version!=='string'||!Number.isInteger(anchor.offset)||!Number.isInteger(anchor.length)||(anchor.length??0)<=0||(anchor.offset??-1)<0)){setAnalysisNoteError('当前候选的原始版本定位不完整；未读取当前正文替代。');return}
    setAnalysisNoteError('')
    const source=anchor?{version:anchor.version!,offset:anchor.offset!,length:anchor.length!,excerpt:anchor.excerpt}:undefined
    evidenceOrigin.current={element:document.activeElement instanceof HTMLElement?document.activeElement:null,scroll:panelHost?.scrollTop??0}
    show({kind:'evidence',noteId,source,returnTo:panel})
    requestAnimationFrame(()=>{if(panelHost)panelHost.scrollTop=0})
  }
  function openMemoryNote(noteId:string,source?:{version?:string;offset?:number;length?:number;excerpt?:string}){
    if(panel?.kind!=='memory'||!noteId)return
    if(source&&(typeof source.version!=='string'||!Number.isInteger(source.offset)||!Number.isInteger(source.length)||(source.offset??-1)<0||(source.length??0)<1))return
    evidenceOrigin.current={element:document.activeElement instanceof HTMLElement?document.activeElement:null,scroll:panelHost?.scrollTop??0}
    show({kind:'evidence',noteId,source:source?{version:source.version!,offset:source.offset!,length:source.length!,excerpt:source.excerpt}:undefined,returnTo:panel})
    requestAnimationFrame(()=>{if(panelHost)panelHost.scrollTop=0})
  }
  function reviewNoteRelation(event:C3NoteReview){
    if(panel?.kind!=='notes')return
    const target:ApprovalTarget=event.kind==='create'?
      {initialBodyId:event.bodyId,initialDraft:{kind:'create',node:event.node,target:event.target,relationKind:event.relationKind,nodeTitle:event.nodeTitle,targetTitle:event.targetTitle}}:
      event.kind==='remove'?{relationId:event.relationId,initialBodyId:event.bodyId,initialRelationAction:'remove'}:{initialTab:'history'}
    const returnTo:NotesPanel=event.noteId?{kind:'notes',target:{noteId:event.noteId,bodyId:event.bodyId},id:++requestId.current}:panel
    openPanel({kind:'approval',target,returnTo})
  }
  function openEvidence(noteId:string,source?:C3EvidenceSource){
    if(panel?.kind!=='approval'||!noteId)return
    evidenceOrigin.current={element:document.activeElement instanceof HTMLElement?document.activeElement:null,scroll:panelHost?.scrollTop??0}
    show({kind:'evidence',noteId,source,returnTo:panel})
    requestAnimationFrame(()=>{if(panelHost)panelHost.scrollTop=0})
  }
  function openDomainNote(noteId:string){
    if(panel?.kind!=='domain'||!noteId)return
    evidenceOrigin.current={element:document.activeElement instanceof HTMLElement?document.activeElement:null,scroll:panelHost?.scrollTop??0}
    show({kind:'evidence',noteId,returnTo:panel})
    requestAnimationFrame(()=>{if(panelHost)panelHost.scrollTop=0})
  }
  function applyChange(receipt:{changeId:string;bodies:Body[]}){
    if(currentInstance.current!==instanceScope||!receipt.changeId||!Array.isArray(receipt.bodies))return
    reloadNotes(value=>value+1);reloadDashboard(value=>value+1)
    // A replayed receipt may describe an older body snapshot. Read the current session instead of writing that snapshot back.
    fetch('/api/session',{cache:'no-store'}).then(async response=>{
      if(!response.ok)return
      const latest:Session=await response.json()
      const latestScope=latest.workspace?JSON.stringify([latest.workspace.path,latest.workspaceId??'',latest.profileInstanceId??latest.workspaceId??'']):'entry'
      if(currentInstance.current===instanceScope&&latestScope===instanceScope&&Array.isArray(latest.bodies))setBodies(latest.bodies)
    }).catch(()=>{})
  }
  function openNotes(target?:NoteTarget) {
    openPanel({kind:'notes',target,id:++requestId.current})
  }
  function locateBody(item:Body){
    locate(item.id)
    requestLocate(value=>value+1)
    closePanel()
  }
  function openEditor(item:Body){
    remember(editOrigin)
    edit(item)
  }
  function closeEditor(){
    edit(undefined)
    returnFocus(editOrigin.current)
  }
  function createBody(kind:Creation,parent:string){
    const siblings=bodies.filter(item=>item.parent===parent).length
    openEditor({id:'',name:'',kind:kind==='星系'?'星系':'天体',
      ...(kind==='星系'?{}:{celestial:kind}),parent,
      x:25+(siblings*31)%51,y:30+(siblings*27)%41,color:'#88ccff'})
  }
  function enter(next:Workspace) {
    const opening=beginWorkspaceActivation()
    setWorkspace(next);setWorkspaceId(undefined);setProfileInstanceId(undefined);setBodies([]);create(false);choose(false)
    fetch('/api/session',{cache:'no-store'}).then(async response=>{
      if(!response.ok)return
      const scoped:Session=await response.json()
      if(backupActivationRef.current===opening&&scoped.workspace?.path===next.path){setWorkspaceId(scoped.workspaceId);setProfileInstanceId(scoped.profileInstanceId)}
    }).catch(()=>{})
    show(undefined);edit(undefined);view(undefined);setMapScope(undefined);setMapSnapshot(undefined);setGlobalGraphRequest(undefined);setLearningRequest(undefined);loadGuide(false);settings(0);refreshMemoryReturn(0);setViewerGuide(false);setGuideForm('icon');setGuideContext('workbench');setConversationRequest(undefined);setPersona(undefined)
    reloadNotes(0);locate(undefined)
  }
  async function saveBodies(next:Body[]) {
    if(!workspace || !token) throw Error('无法保存，请先打开工作区。')
    let result:Response
    try {
      result=await fetch('/api/bodies?path='+encodeURIComponent(workspace.path),{
        method:'PUT',headers:{'Content-Type':'application/json','X-Session':token},
        body:JSON.stringify(next)
      })
    } catch { throw Error('保存失败，请检查本机服务后重试。') }
    if(!result.ok){
      if(result.status===409) {
        const data=await result.json().catch(()=>null)
        throw Error(typeof data?.detail==='string'?data.detail:'工作区已变更，请刷新后重试。')
      }
      if(result.status===422) throw Error('无法保存：请检查天体类型、上级归属和名称。')
      throw Error('保存失败，请检查工作区后重试。')
    }
    const saved:Body[]=await result.json()
    setBodies(saved)
    return saved
  }
  async function returnFromCompatibility(openGuideAfter=false,guideSettings=false){
    const opening=beginWorkspaceActivation()
    try {
      const response=await fetch('/api/session',{cache:'no-store'})
      if(!response.ok) throw Error()
      const next:Session=await response.json()
      if(backupActivationRef.current!==opening)return
      setWorkspace(next.workspace)
      setWorkspaceId(next.workspaceId);setProfileInstanceId(next.profileInstanceId)
      setBodies(next.bodies ?? [])
      reloadNotes(value=>value+1)
      if(workspace?.path!==next.workspace?.path||profileInstanceId!==next.profileInstanceId){show(undefined);loadGuide(false)}
      closeViewer()
      if(openGuideAfter){setGuideContext('workbench');loadGuide(true);if(guideSettings)settings(n=>n+1);show({kind:'guide'})}
    } catch {window.location.reload()}
  }

  useEffect(()=>{
    setPersona(undefined);if(!workspace||!token)return;const controller=new AbortController();
    readC6Settings({path:workspace.path,token,signal:controller.signal}).then(value=>{if(!controller.signal.aborted&&typeof value.name==='string')setPersona(value)}).catch(()=>{})
    return()=>controller.abort()
  },[instanceScope,token])
  useEffect(()=>{
    if(!workspace || !token || coldLink.present) return
    // Respect the user's existing opt-in without creating a dependency on a 3D view.
    const controller=new AbortController()
    fetch('/api/v1/planner?path='+encodeURIComponent(workspace.path),{signal:controller.signal})
      .then(response=>response.ok?response.json():undefined)
      .then(preference=>{
        if(!controller.signal.aborted && preference?.startup===true) show(value=>value ?? {kind:'today'})
      }).catch(()=>{})
    return()=>controller.abort()
  },[workspace?.path,token])

  useEffect(()=>{if(panel?.kind!=='reclassification')historyRequest.current?.abort()},[panel?.kind])
  useEffect(()=>{
    if(viewer && viewer.kind!=='classic' && viewer.kind!=='compat') sceneHeading.current?.focus({preventScroll:true})
  },[viewer])
  useEffect(()=>{
    if(panel&&(!viewer||viewerGuide)) drawerHeading.current?.focus({preventScroll:true})
  },[panel?.kind,viewerGuide])
  useEffect(()=>{
    if(!viewer && !panel) return
    const action=(e:KeyboardEvent)=>{
      if(e.key!=='Escape' || e.defaultPrevented || document.querySelector('dialog[open]') || viewer?.kind==='classic' || viewer?.kind==='compat')return
      // An active flight owns its keyboard/pointer navigation and must return to its real orbit, not jump to the workbench.
      if(viewer && !viewerGuide && document.querySelector('[data-flight-active="true"]'))return
      e.preventDefault()
      if(viewer && !viewerGuide) closeViewer()
      else closePanel()
    }
    window.addEventListener('keydown',action)
    return()=>window.removeEventListener('keydown',action)
  // The actual destination (including returnTo and the current scroll host) must
  // follow drawer-to-drawer transitions even while a panel remains open.
  },[viewer,panel,panelHost,viewerGuide])

  return <DisplayContext.Provider value={t}>
    <div hidden={!!viewer}>
      {isPersonal && workspace && token && <div hidden={choosing}>
        <div inert={!!panel&&panel.kind!=='guide'||!!body}><V2RWorkbench key={instanceScope} compactAvailable={session?.features?.compactWorkbench===1} managedAvailable={session?.features?.managedIndex===1} bulkAvailable={session?.features?.managedBulkCapture===1} publishAvailable={session?.features?.managedBulkPublish===1} managedActivationEpoch={backupActivation} compactSuspended={!!panel||!!body||!!viewer} compactPolicyRevision={approvalPolicyRevision} workspace={workspace} token={token} bodies={bodies}
          projectEvidence={<Suspense fallback={<span>读取成果入口…</span>}><ProjectEvidence
            access={{path:workspace.path,token,workspaceId,profileInstanceId}}
            onOpenVerification={openProjectVerification} onOpenCandidate={openProjectCandidate} onChanged={()=>reloadDashboard(n=>n+1)}/></Suspense>}
          onCreate={createBody} onEditBody={openEditor} onOpenUniverse={(focusId)=>openViewer({kind:'personal',focusId})}
          onExploreDemo={()=>openViewer({kind:'demo',bodies:DEMO.map(item=>({...item}))})}
          onCloseWorkspace={()=>{choose(true);show(undefined)}} onOpenNotes={openNotes}
          onOpenToday={()=>openPanel({kind:'today'})} onOpenGraph={item=>openPanel({kind:'graph',id:item.id})}
          onOpenReaderGuide={()=>openGuide('reading')} guideName={persona?.name} onOpenTasks={()=>openMemory('tasks')} onOpenManagement={()=>openPanel({kind:'manage'})}
          onOpenSuggestions={openSuggestions} onOpenRelationInspect={openRelationInspect} onOpenReclassification={openReclassification} onOpenApproval={initialBodyId=>openApproval({initialBodyId})} onOpenDomain={initialBodyId=>openDomain({initialMode:'domain',initialBodyId})} onOpenAnalysis={initialBodyId=>openAnalysis({initialBodyId})} dashboardRevision={dashboardRevision}
          language={lang as 'zh-CN'|'en'} notesRevision={notesRevision}
          initialBodyId={locateId} locateRevision={locateRevision}
          workspaceId={workspaceId} profileInstanceId={profileInstanceId} coldNote={coldNote} onCloseColdNote={closeColdNote}
          onOpenPlot={(planetId,plotId)=>openViewer({kind:'personal',focusId:planetId,plotId})}
          onPlanetLifecycleApplied={applyChange} onOpenVerification={openVerification} globalGraphs={globalGraphs} onExpandGraph={expandGlobal} onPreviewGlobalImport={previewGlobalImport} openGlobalRequest={globalGraphRequest} openLearningRequest={learningRequest} onOpenAssessment={openAssessment}
          onSurfaceChanged={()=>reloadNotes(value=>value+1)}/></div>
        {body && !choosing && <div className="v2r-dialog">
          <BodyEditor key={body.id || body.celestial || body.kind} body={body} bodies={bodies} tagScope={session?.features?.celestialTags===1&&workspaceId?{path:workspace.path,token,workspaceId,profileInstanceId:profileInstanceId??null}:undefined}
            close={closeEditor} save={async next=>{await saveBodies(next)}}/>
        </div>}

      </div>}
      {(!isPersonal || choosing) && <main className="v2r-entry" data-testid="v2r-entry">
        <header><strong>知穹 <span>COGNISPHERE</span></strong>{display}</header>
        <article>
          <p className="v2r-entry-mark" aria-hidden="true">◇</p>
          <h1>{t(staticOpened?'我的知识宇宙':'开启你的知识宇宙')}</h1>
          {coldLink.present&&!isPersonal&&<p role="alert">笔记链接需要打开拥有权限的原工作区；当前未读取笔记。</p>}
          <p>{t(staticOpened?'本机服务未连接，当前不会保存数据。':'本机使用，无需登录')}</p>
          {workspace && choosing && <button onClick={()=>{choose(false);create(false)}}>{t('返回工作台')}</button>}
          {token ? <>
            {creating ? <CreateWorkspace token={token} enter={enter} cancel={()=>create(false)}/>
              : <><button onClick={()=>create(true)}>{t('创建工作区')}</button><OpenWorkspace token={token}/></>}
            <Suspense fallback={null}><Backup token={token} active={!!workspace} workspacePath={workspace?.path} workspaceId={workspaceId} profileInstanceId={profileInstanceId} activationEpoch={backupActivation} language={lang as 'zh-CN'|'en'}/></Suspense>
          </> : !staticOpened && <button onClick={()=>openStatic(true)}>{t('进入空白宇宙')}</button>}
          <button onClick={()=>openViewer({kind:'demo',bodies:DEMO.map(item=>({...item}))})}>{t('体验演示宇宙')}</button>
        </article>
      </main>}
    </div>
        {isPersonal&&workspace&&token&&!choosing&&(!viewer||viewer.kind==='personal')&&<V2RGuideLauncher key={'launcher:'+instanceScope} path={workspace.path} token={token} workspaceIdentity={instanceScope} name={persona?.name} revision={dashboardRevision+approvalPolicyRevision} visible={!panel&&!body} open={panel?.kind==='guide'} testId={viewer?'v2r-c6-guide-scene':'v2r-c6-guide-launcher'} onOpen={()=>openGuide(viewer?'star-map':'workbench')} onClose={closePanel} onOpenWarning={openSuggestions}/>}
        {isPersonal&&workspace&&token&&(panel || guideLoaded) && !choosing && <aside hidden={!panel||!!viewer&&!viewerGuide} className="v2r-panel" data-panel-kind={panel?.kind} role={panel?.kind==='guide'?'dialog':undefined} aria-label={t(panel?.kind==='guide'?'AI 向导':'工作台工具')} ref={mountPanel}>
          <header>
            <h2 ref={drawerHeading} tabIndex={-1}>{t(panel?.kind==='guide'?'AI 向导':panel?.kind==='notes'?'列表与笔记':
              panel?.kind==='today'?'学习计划':panel?.kind==='assessment'?'学习成果评估':panel?.kind==='verification'?'知识核验':panel?.kind==='knowledge-map'?'AI 知识拓展图':panel?.kind==='graph'?'知识关系图':panel?.kind==='suggestions'?'统一建议区':panel?.kind==='relation-inspect'?'关系与原始依据':panel?.kind==='reclassification'?'知识重新归类':panel?.kind==='approval'?'关系与变更审批':panel?.kind==='evidence'?panel.returnTo.kind==='domain'||panel.returnTo.kind==='analysis'||panel.returnTo.kind==='memory'?'资料原文':'原始依据':panel?.kind==='domain'?'建星与建域审批':panel?.kind==='analysis'?'候选分析与协作':panel?.kind==='memory'?'向导任务与记忆':'管理')}</h2>
            <button onClick={closePanel}>{t(panel?.kind==='guide'&&panel.returnTo?.kind==='knowledge-map'?'返回拓展图':panel?.kind==='guide'?'收起向导':panel?.kind==='evidence'?panel.returnTo.kind==='domain'?'返回建域审批':panel.returnTo.kind==='analysis'?'返回候选分析':panel.returnTo.kind==='memory'?'返回任务与记忆':panel.returnTo.kind==='relation-inspect'?'返回关系原始依据':'返回变更审批':(panel?.kind==='approval'||panel?.kind==='domain'||panel?.kind==='analysis'||panel?.kind==='memory')&&panel.returnTo?.kind==='guide'?'返回向导':(panel?.kind==='domain'||panel?.kind==='analysis'||panel?.kind==='memory')&&panel.returnTo?.kind==='manage'?'返回管理':(panel?.kind==='approval'||panel?.kind==='domain')&&panel.returnTo?.kind==='analysis'?'返回候选分析':(panel?.kind==='approval'||panel?.kind==='domain'||panel?.kind==='analysis')&&panel.returnTo?.kind==='memory'?'返回任务与记忆':panel?.kind==='approval'&&panel.returnTo?.kind==='graph'?'返回关系图':(panel?.kind==='approval'||panel?.kind==='suggestions')&&panel.returnTo?.kind==='relation-inspect'?'返回关系原始依据':(panel?.kind==='relation-inspect'||panel?.kind==='reclassification')&&panel.returnTo?.kind==='notes'?'返回原始笔记':panel?.kind==='approval'&&panel.returnTo?.kind==='suggestions'?'返回建议':panel?.kind==='domain'&&panel.returnTo?.kind==='knowledge-map'?'返回拓展图':panel?.kind==='knowledge-map'&&panel.returnTo?.kind==='guide'?'返回向导':panel?.kind==='suggestions'&&panel.returnTo?.kind==='guide'?'返回向导':panel?.kind==='suggestions'&&panel.returnTo?.kind==='memory'?'返回任务':panel?.kind==='suggestions'&&panel.returnTo?.kind==='manage'?'返回管理':panel?.kind==='approval'&&panel.returnTo?.kind==='notes'?'返回笔记档案':viewerGuide?'返回三维探索':'返回工作台')}</button>
          </header>
          <LoadBoundary key={workspace.path} fallback={<p role="alert">{t('无法加载工作台工具，请刷新后重试。')}</p>}>
            <Suspense fallback={<p role="status">{t('正在加载…')}</p>}>
              {panel?.kind==='manage' && <>
                <section className="r08-settings">
                  <h3>界面与服务</h3>
                  {display}
                  <div className="v2r-panel-actions">
                  <button onClick={()=>{settings(value=>value+1);openPanel({kind:'guide'})}}>授权中心 · API 配置</button>
                  <button type="button" data-testid="v2r-c6-open-memory-manage" onClick={()=>openMemory('settings')}>向导任务与记忆设置</button>
                  <button onClick={()=>openSuggestions()}>查看建议</button>
                  </div>
                  {session?.features?.managedIndex===1&&workspaceId&&<details><summary>{lang==='en'?'Managed local snapshots (optional)':'本机受管快照（可选）'}</summary>
                    <p>{lang==='en'?'Original Markdown remains the default; snapshots are optional and do not count as learning outcomes.':'原始 Markdown 仍是默认方式；受管快照不自动搬迁、不代表学习成果。'}</p>
                    <a href={'/?'+new URLSearchParams({view:'title-index',catalogWorkspace:workspaceId,catalogProfile:profileInstanceId??''})}>{lang==='en'?'Manage snapshots in knowledge search':'前往知识查找，按需管理受管快照'}</a>
                  </details>}
                  <details><summary>资料导入与公开分享</summary>
                <button type="button" data-testid="v2r-open-import-approval" onClick={()=>openDomain({initialMode:'material'})}>选择性资料导入与归类</button>
                <Sharing key={instanceScope} path={workspace.path} token={token} bodies={bodies} onApplied={applyChange} tagExport={session?.features?.publicTagExport===1} tagImport={session?.features?.publicTagImport===1}/>
                  </details>
                  <details><summary>工作区、备份与迁移</summary>
                <Backup token={token} active workspacePath={workspace.path} workspaceId={workspaceId} profileInstanceId={profileInstanceId} activationEpoch={backupActivation} language={lang as 'zh-CN'|'en'}/>
                <button onClick={()=>{closePanel();choose(true);create(true)}}>{t('创建工作区')}</button>
                <OpenWorkspace token={token}/>
                  </details>
                  <details><summary>其他工具与兼容视图</summary>
                    <div className="v2r-panel-actions">
                  <button onClick={()=>openPanel({kind:'today'})}>{t('今日工作台')}</button>
                  <button onClick={()=>openNotes()}>{t('列表与笔记')}</button>
                  <button disabled={!bodies.length} onClick={()=>openViewer({kind:'compare',bodies:bodies.map(item=>({...item}))})}>{t('以当前结构预览')}</button>
                  <button onClick={()=>openViewer({kind:'compat'})}>{t('查看兼容星图')}</button>
                    </div>
                <p>{t('对照预览仅复制当前天体结构，不写入个人工作区。')}</p>
                <Controls workspacePath={workspace.path} token={token} bodies={bodies} focusBody={locateBody} onOpenReview={()=>openAssessment({reviewQueue:true})}/>
                  </details>
                </section>
              </>}
              {guideLoaded && <div hidden={panel?.kind!=='guide'}>
                <Chat key={instanceScope} token={token} path={workspace.path} bodies={bodies} scopedGuide={true} workspaceIdentity={instanceScope}
                  onOpenSuggestions={openSuggestions} onOpenKnowledgeMap={openKnowledgeMap} onOpenApprovalHub={()=>openApproval({initialTab:'history'})} onOpenAnalysisHub={()=>openAnalysis({})} onNotesChanged={()=>reloadNotes(v=>v+1)} onOpenProposal={proposalId=>openApproval({proposalId})}
                  settingsRequest={settingsRequest} persona={persona} guideForm={guideForm} onGuideFormChange={setGuideForm} guideContext={guideContext} guideVisible={panel?.kind==='guide'&&(!viewer||viewerGuide)} allowGuide3D={!!viewerGuide&&panel?.kind==='guide'&&guideContext==='star-map'} onOpenGuide3D={!viewer?openGuide3D:undefined} conversationRequest={conversationRequest} journalRevision={dashboardRevision} onOpenJournal={openMemory} locate={locateBody} onOpenDomain={openDomain} onOpenAnalysis={openAnalysis} onPlanChanged={()=>reloadDashboard(n=>n+1)} onOpenLearningRoute={openLearningRoute} onOpenAssessment={openAssessment}
                  onLocateKnowledge={plot=>openAssessment({knowledgeId:plot.knowledgeId,plotId:plot.id})}/>
              </div>}
              {memory&&<section hidden={panel?.kind!=='memory'} aria-label="向导任务与记忆" data-testid="v2r-c6-journal-drawer">
                <C6MemoryFlow key={'memory:'+instanceScope+':'+memory.initialTab} path={workspace.path} token={token} workspaceIdentity={instanceScope} initialTab={memory.initialTab} scopeId={memory.scopeId} visible={panel?.kind==='memory'&&(!viewer||viewerGuide)} refreshRevision={dashboardRevision+memoryReturnRevision} onOpenTask={reopenTask} onOpenMaintenance={()=>openSuggestions({tab:'scan'})} onOpenNote={openMemoryNote} onDismiss={closePanel} onSettingsChanged={setPersona} onOpenConversation={openRecordedConversation}/>
              </section>}
              {analysis&&<section hidden={panel?.kind!=='analysis'} aria-label="候选分析与协作" data-testid="v2r-analysis-drawer">
                {analysisNoteError&&<p role="alert">{analysisNoteError}</p>}
                <C5Flow key={'analysis:'+instanceScope+':'+(analysis.target.resumeTaskId??analysis.target.taskId??'manual')} path={workspace.path} token={token} workspaceIdentity={instanceScope} bodies={bodies} refreshRevision={dashboardRevision} {...analysis.target}
                  onOpenRelation={proposalId=>openApproval({proposalId})} onOpenDomain={proposalId=>openDomain({proposalId})} onOpenNote={openAnalysisNote} onDismiss={closePanel}
                  onLocate={target=>{if(target.noteId){openAnalysisNote(target.noteId);return}const real=bodies.find(b=>b.id===target.bodyId);if(real){locate(real.id);requestLocate(n=>n+1);show(undefined);reloadDashboard(n=>n+1);returnFocus(drawerOrigin.current)}}}/>
              </section>}
              {domain&&<section hidden={panel?.kind!=='domain'} aria-label={t('建星与建域审批')} data-testid="v2r-domain-drawer">
                <C4DomainFlow key={'domain:'+instanceScope+':'+(domain.target.proposalId??domain.target.initialMode??'manual')} path={workspace.path} token={token} workspaceIdentity={instanceScope} bodies={bodies} {...domain.target} onApplied={applyChange} onOpenNote={openDomainNote} onDismiss={closePanel}/>
              </section>}
              {approval&&<section hidden={panel?.kind!=='approval'} aria-label="关系与变更审批" data-testid="v2r-approval-drawer">
                <C3RelationPolicy key={'policy:'+instanceScope} path={workspace.path} token={token} initialBodyId={approvalGalaxy(approval.target.initialBodyId)} onChanged={()=>bumpApprovalPolicy(n=>n+1)}/>
                <C3ApprovalFlow key={'flow:'+instanceScope} path={workspace.path} token={token} workspaceIdentity={instanceScope} bodies={bodies} {...approval.target}
                  policyRevision={approvalPolicyRevision} onApplied={applyChange} onOpenNote={openEvidence} onDismiss={closePanel}/>
              </section>}
              {panel?.kind==='evidence'&&<Suspense fallback={<p role="status">正在载入原文阅读器…</p>}><C3EvidenceReader
                key={instanceScope+':'+panel.noteId+':'+(panel.source?.version??'current')} path={workspace.path} noteId={panel.noteId} source={panel.source} workspaceId={workspaceId}/>
              </Suspense>}
              {panel?.kind==='notes' && <Notes key={instanceScope+":"+panel.id} workspacePath={workspace.path} workspaceId={workspaceId} profileInstanceId={profileInstanceId} workspaceInstanceScope={instanceScope} token={token} bodies={bodies} onOpenExamDiagnosis={openExamDiagnosis} onAssessmentChanged={()=>reloadDashboard(n=>n+1)} onOpenProjectVerification={openProjectVerification} onOpenProjectCandidate={openProjectCandidate}
                locate={locateBody} requested={panel.target} onSaved={()=>reloadNotes(value=>value+1)} onReviewRelation={reviewNoteRelation} onOpenRelationInspect={openRelationInspect} onOpenReclassification={openReclassification}
                onOpenMap={()=>openViewer({kind:'personal',focusId:panel.target?.bodyId})}/>}
              {relationInspect&&<section hidden={panel?.kind!=='relation-inspect'} data-testid="v2r-d3-relation-drawer">
                <D3NoteRelationsPanel key={'d3:'+instanceScope+':'+relationInspect.target.noteId} path={workspace.path} token={token} workspaceIdentity={instanceScope} workspaceId={workspaceId}
                  target={relationInspect.target} visible={panel?.kind==='relation-inspect'} refreshRevision={notesRevision+dashboardRevision}
                  onOpenReference={openRelationReference} onOpenSuggestion={suggestionId=>openSuggestions({tab:'suggestions',suggestionId})}
                  onOpenRelation={relationId=>openApproval({relationId})}/>
              </section>}
              {panel?.kind==='reclassification'&&<section data-testid="v2r-d4-reclassification-drawer">
                {historyError&&<p role="alert">{historyError}</p>}
                <D4ReclassificationPanel key={'d4:'+instanceScope} path={workspace.path} token={token} workspaceIdentity={instanceScope} bodies={bodies} target={panel.target}
                  visible={!viewer} refreshRevision={dashboardRevision} onApplied={applyChange} onLocateHistory={(id,target)=>void locateMigrationHistory(id,target)}/>
              </section>}
              {suggestions&&<section hidden={panel?.kind!=='suggestions'} data-testid="v2r-d2-suggestions-drawer">
                <D2MaintenancePanel key={'d2:'+instanceScope} workspaceIdentity={instanceScope} path={workspace.path} token={token}
                  visible={panel?.kind==='suggestions'} target={suggestions.target} refreshRevision={dashboardRevision}
                  onOpenEvidence={openSuggestionEvidence} onOpenApproval={proposalId=>openApproval({proposalId})}
                  onOpenHistory={changeId=>openApproval({initialTab:'history',initialChangeId:changeId})}
                  onChanged={()=>reloadDashboard(n=>n+1)}/>
              </section>}
              {knowledgeMap&&<section hidden={panel?.kind!=='knowledge-map'} data-testid="v2r-g3-map-drawer"><G3KnowledgeMapPanel key={'map:'+instanceScope} path={workspace.path} token={token} workspaceIdentity={instanceScope} bodies={bodies} visible={panel?.kind==='knowledge-map'} target={knowledgeMap.target} refreshRevision={dashboardRevision+approvalPolicyRevision+notesRevision} onScopeChanged={mapScopeChanged} onGraphsChanged={()=>reloadMap(n=>n+1)} onOpenDomain={proposalId=>openDomain({proposalId})} onOpenGraph={openGlobalGraph} onOpenAISettings={mapAISettings} onDismiss={closePanel}/></section>}
              {panel?.kind==='verification'&&<G3VerificationRoute key={instanceScope+':'+panel.target.plotId+':'+(panel.target.taskId??'new')} path={workspace.path} token={token} workspaceId={workspaceId} profileInstanceId={profileInstanceId} target={panel.target} startOnOpen onConfigureAI={verificationAISettings} onDismiss={closePanel} onChanged={()=>reloadDashboard(n=>n+1)} onOpenProjectVerification={openProjectVerification} onOpenProjectCandidate={openProjectCandidate}/>}
              {keepTodayMounted() && <section hidden={panel?.kind!=='today'}><E1Planner key={instanceScope} token={token} path={workspace.path} workspaceId={workspaceId} profileInstanceId={profileInstanceId} refreshRevision={dashboardRevision} onChanged={()=>reloadDashboard(n=>n+1)} onOpenLearningRoute={openLearningRoute} onOpenAssessment={openAssessment} onOpenExamDiagnosis={openExamDiagnosis} onOpenProjectVerification={openProjectVerification} onOpenProjectCandidate={openProjectCandidate}/></section>}
              {panel?.kind==='assessment'&&<E1AssessmentRoute key={instanceScope+JSON.stringify(panel.target)} path={workspace.path} token={token} workspaceId={workspaceId} profileInstanceId={profileInstanceId} bodies={bodies} target={panel.target} onDismiss={closePanel} onOpenResourceAssessment={openResourceAssessment} onOpenLearningRoute={openLearningRoute} onAssessmentChanged={()=>reloadDashboard(n=>n+1)} onOpenProjectCandidate={openProjectCandidate}/>}
              {openGraph && <div hidden={panel?.kind!=='graph'}><PlanetGraph key={openGraph.id} path={workspace.path} root={openGraph.id} revision={notesRevision}
                onClose={closePanel} closeLabel={t('关闭知识关系图')} onTarget={id=>show({kind:'graph',id})}
                onOpenApproval={relationId=>openApproval({relationId,initialBodyId:openGraph.id})}/></div>}
            </Suspense>
          </LoadBoundary>
        </aside>}
    {viewer && viewer.kind!=='classic' && viewer.kind!=='compat' && <main className="v2r-viewer" data-mode={viewer.kind} inert={viewerGuide&&!!panel}>
      <header>
        <h1 ref={sceneHeading} tabIndex={-1}>{t(viewer.kind==='compare'?'结构对照预览':viewer.kind==='demo'?'演示宇宙':'三维探索')}</h1>
        {viewer.kind!=='personal' && <>
          <p>{t(viewer.kind==='demo'?'示例节点不会写入你的宇宙':'对照预览仅复制当前天体结构，不写入个人工作区。')}</p>
          <button onClick={closeViewer}>{t('退出演示')}</button>
          {viewer.kind==='demo' && <button onClick={()=>view({kind:'classic'})}>{t('体验经典演示')}</button>}
        </>}
      </header>
      <LoadBoundary fallback={<div role="alert">
        <p>{t('无法开启三维视图，仍可在知识工作台中学习。')}</p>
        <button onClick={closeViewer}>{t('返回工作台')}</button>
      </div>}>
        <Suspense fallback={<div><p role="status">{t('正在加载三维场景…')}</p>
          <button onClick={closeViewer}>{t('返回工作台')}</button></div>}>
          <UniverseScene key={viewer.kind==='personal'?instanceScope:viewer.kind} bodies={viewer.kind==='personal'?bodies:viewer.bodies} focusId={viewer.focusId} onClose={closeViewer}
            workspacePath={viewer.kind==='personal'?workspace?.path:undefined} token={viewer.kind==='personal'?token:undefined}
            workspaceId={viewer.kind==='personal'?workspaceId:undefined} profileInstanceId={viewer.kind==='personal'?profileInstanceId:undefined} workspaceInstanceScope={viewer.kind==='personal'?instanceScope:undefined} onOpenMasteryAssessment={viewer.kind==='personal'?openSceneMasteryAssessment:undefined}
            initialPlotId={viewer.kind==='personal'?viewer.plotId:undefined} initialHistoryId={viewer.kind==='personal'?viewer.historyId:undefined} initialHistoryDestination={viewer.kind==='personal'?viewer.historyDestination:undefined} onOpenRelationInspect={viewer.kind==='personal'?openRelationInspect:undefined} onOpenReaderGuide={viewer.kind==='personal'?()=>openGuide('reading'):undefined} guideName={persona?.name} guideOverlayActive={viewerGuide&&!!panel} navigationRevision={dashboardRevision+approvalPolicyRevision+notesRevision} onOpenMaintenanceSuggestion={viewer.kind==='personal'?suggestionId=>openSuggestions({tab:'suggestions',suggestionId}):undefined}/>
        </Suspense>
      </LoadBoundary>
    </main>}
    {viewer?.kind==='compat' && <LoadBoundary fallback={<button onClick={closeViewer}>{t('返回工作台')}</button>}>
      <Suspense fallback={<button onClick={closeViewer}>{t('返回工作台')}</button>}>
        <LegacyApp session={{workspace,bodies,token:token!}} onExit={()=>void returnFromCompatibility()} onExitGuide={showSettings=>void returnFromCompatibility(true,showSettings)}/>
      </Suspense>
    </LoadBoundary>}
    {viewer?.kind==='classic' && <LoadBoundary fallback={<button onClick={closeViewer}>{t('退出演示')}</button>}>
      <Suspense fallback={<button onClick={closeViewer}>{t('退出演示')}</button>}>
        <LegacyApp initialMode="demo" onExit={closeViewer}/>
      </Suspense>
    </LoadBoundary>}
  </DisplayContext.Provider>
}
