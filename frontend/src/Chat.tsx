import {DirectRouteReview} from './DirectRouteReview'
import {startC5,readC5} from './C5Client'
import {mergeKnowledgeExpansion} from './G3KnowledgeMapClient'
import {PlanDiff} from './E1Planner'
import {confirmE1Plan,type E1Plan,type E1PlanPreview} from './E1LearningClient'
import { guideIntent } from './guideIntent'
import { useText } from './Display'
import { usePersonalization } from './Personalization'
import { Maintenance } from "./Maintenance"
import { Comparison, parseAnalogy, type Analogy } from './Analogy'
import { Goals, extractGoal, type Goal } from './Goals'
import { StructurePreview, parseStructure, type Structure } from './Structure'
import { Proposal, parsePlan, type Plan } from './Proposal'
import type { Body } from './BodyEditor'
import { useEffect, useId, useLayoutEffect, useRef, useState, type KeyboardEvent, type UIEvent } from 'react'
import './chat.css'
import { OnlineSettings, ScopedGuideSettings } from './OnlineSettings'
import {guideSettings,addSuggestion,type GuideSettings} from './GuideClient'
import {useC6Draft,type C6DraftState,type C6DraftTicket} from './C6GuideDraft'
import {V2RSkillEditor} from './V2RSkillEditor'
import {V2RSkillRecommendation,recommendationIntent} from './V2RSkillRecommendation'
import {GuideAccess,type GuideScope,type GuideMaterialGrant} from './V2RGuideAccess'
import {C6GuideVisual,type C6GuideForm} from './C6GuideVisual'
import {useC6ChatJournal} from './C6ChatJournal'
import type {C6Settings,C6Turn} from './C6MemoryClient'
import {D2GuideSuggestionHint} from './D2GuideSuggestionHint'
import type {D2MaintenanceTarget} from './D2MaintenanceClient'
import type {G3KnowledgeMapTarget} from './G3KnowledgeMapClient'
import {g3KnowledgeMapIntent} from './G3KnowledgeMapIntent'
import {E1GoalPanel,type E1AssessmentTarget} from './E1GoalPanel'
import {G5AssessmentSession} from './G5AssessmentSession'
import {G4GrantSummary} from './G4GrantSummary'
import {S10GrantControls} from './S10GrantControls'
import {S10ExternalAgentPanel,isManualCliMode,cliModeProvider,type S10ExternalAgentHandle,type S10ExternalMode} from './S10ExternalAgentPanel'
import {activeWorkbenchBodies} from './V2RActiveCelestials'
import {isAgentGrantActive,directSession,queryAgentGrant,revokeAgentGrant,previewAgentAction,type AgentGrantBinding} from './S10AgentClient'
type RecommendedMode='planet'|'domain'|'relation'|'analysis'|'study'
type ReplyOrigin={replyId:string;receipt:string}
type GuideMessage={question:string;answer:string;rawReply?:string;origin?:ReplyOrigin;proposalId?:string;domainProposalId?:string;domainMode?:'planet'|'domain';mapTarget?:G3KnowledgeMapTarget;reviewEntry?:boolean}

/** Focus and reveal only inside the tools scroll pane, not the workbench underneath. */
function focusTool(pane:HTMLElement|null,control:HTMLElement|null|undefined){
  if(!pane||!control||!pane.contains(control))return
  control.focus({preventScroll:true})
  const bounds=pane.getBoundingClientRect(),target=control.getBoundingClientRect()
  if(target.top<bounds.top||target.height>bounds.height) pane.scrollTop+=target.top-bounds.top-8
  else if(target.bottom>bounds.bottom) pane.scrollTop+=target.bottom-bounds.bottom+8
}

export function Chat(props:Parameters<typeof Conversation>[0]) {
  return <Conversation key={JSON.stringify([props.path??null,props.workspaceIdentity??null])} {...props}/>
}

function Conversation({settingsRequest=0,token,path,commit,bodies=[],locate,onLocateKnowledge,scopedGuide=false,workspaceIdentity,onOpenSuggestions,onNotesChanged,onOpenProposal,onOpenDomain,onOpenAnalysis,onOpenAnalysisHub,onOpenApprovalHub,onOpenKnowledgeMap,onPlanChanged,onOpenLearningRoute,onOpenAssessment,persona,guideForm='icon',onGuideFormChange,guideContext='workbench',guideVisible=true,allowGuide3D=false,onOpenGuide3D,conversationRequest,journalRevision,onOpenJournal}: {settingsRequest?:number,locate:(body:Body)=>void,bodies?:Body[],token:string,path?:string,commit?:(added:Body[])=>Promise<void>,onLocateKnowledge?:(plot:import('./V2RSurfaceClient').KnowledgePlot)=>void,scopedGuide?:boolean,workspaceIdentity?:string,onOpenSuggestions?:(target?:D2MaintenanceTarget)=>void,onNotesChanged?:()=>void,onOpenProposal?:(id:string)=>void,onOpenDomain?:(target:{proposalId?:string;initialMode?:'planet'|'domain';initialTitle?:string})=>void,onOpenAnalysis?:(target:{scopeId:string;skillId:string;skillVersion:number;initialPrompt:string;initialMode?:'chapters'|'analogy'|'planning'})=>void,onOpenAnalysisHub?:()=>void,onOpenApprovalHub?:()=>void,onOpenKnowledgeMap?:(target?:G3KnowledgeMapTarget)=>void,onPlanChanged?:()=>void,onOpenLearningRoute?:(goalId:string)=>void,onOpenAssessment?:(target:E1AssessmentTarget)=>void,persona?:C6Settings,guideForm?:C6GuideForm,onGuideFormChange?:(form:C6GuideForm)=>void,guideContext?:'workbench'|'star-map'|'reading',guideVisible?:boolean,allowGuide3D?:boolean,onOpenGuide3D?:()=>void,conversationRequest?:{id:string;serial:number},journalRevision?:number,onOpenJournal?:(tab:'tasks'|'memory'|'settings',scopeId?:string)=>void}) {
  const t=useText()
  const scoped=!!(scopedGuide&&path)
  const scope=path?'?path='+encodeURIComponent(path):''
  const recordKey = 'galaxy-discussions:' + (scoped?workspaceIdentity??path:path)
  const [records, save] = useState<Pick<Plan,'name'|'discussion'>[]>(() =>
    scoped?[]:JSON.parse(localStorage.getItem(recordKey) || '[]'))
  const [goal, interview] = useState<Goal>()
  const [goalToolsOpen,showGoalTools]=useState(false)
  const [tree, setTree] = useState<Structure>()
  const [generation, advance] = useState(0)
  const [plan, preview] = useState<Plan>()
  const [mode, choose] = useState(() => {
    if(scoped)return 'skip'
    const saved = localStorage.getItem('ai-mode')
    return saved && ['local','online','skip'].includes(saved) ? saved : ''
  })
  const [endpoint, address] = useState(() => !scoped&&localStorage.getItem('ai-address') || 'http://127.0.0.1:11434/v1')
  const [model, select] = useState(() => !scoped&&localStorage.getItem('ai-model') || '')
  const [legacyPrompt,legacyDraft]=useState('')
  const durable=useC6Draft(path,token,scoped)
  const prompt=scoped?durable.prompt:legacyPrompt
  const draft=scoped?durable.edit:legacyDraft
  const [profile,setProfile]=useState<GuideSettings>()
  const [profileError,setProfileError]=useState(''),[profileRetry,retryProfile]=useState(0)
  const [paid,setPaid]=useState(false)
  const [externalMode,setExternalMode]=useState<S10ExternalMode>('builtin'),[externalReady,setExternalReady]=useState(false)
  const externalAgent=useRef<S10ExternalAgentHandle>(null)
  const retry=useRef<{binding:string;key:string;grantId:string;body:string}|undefined>(undefined)
  const [agentRoute,setAgentRoute]=useState<{draft:import('./E1LearningClient').E1GoalDraft;key:string;context:C6DraftTicket['context']}>()
  const [agentPlan,setAgentPlan]=useState<{value:E1PlanPreview&{before:E1Plan};key:string;context:C6DraftTicket['context']}>()
  const [assessmentGrantRevision,bumpAssessmentGrantRevision]=useState(0)
  const [agentGrant,setAgentGrant]=useState<AgentGrantBinding>(),[taskMode,setTaskMode]=useState(false),[grantToolsOpen,setGrantToolsOpen]=useState(false)
  const [accessScope,setAccessScope]=useState<GuideScope>(),[materialGrant,setMaterialGrant]=useState<GuideMaterialGrant>(),[accessRevision,refreshAccess]=useState(0)
  const [activeSkill,setActiveSkill]=useState<{id:string,version:number,selector:string,capabilities:string[],recommendedMode?:RecommendedMode}>()
  const [directFee,setDirectFee]=useState(''),[directId,setDirectId]=useState<string>()
  useEffect(()=>{if(profile)setDirectFee(profile.directFeeCap==null?'':String(profile.directFeeCap))},[path,profile?.revision,profile?.directFeeCap])
  const [scopeOpenRequest,requestScopeOpen]=useState(0)
  const [authorizationOpenRequest,requestAuthorizationOpen]=useState(0)
  const [notePreview,previewNote]=useState<number>()
  const [candidateTopic,setCandidateTopic]=useState('')
  const [savedNotes,setSavedNotes]=useState<number[]>([]),[savedSuggestions,setSavedSuggestions]=useState<number[]>([])
  const noteKeys=useRef(new Map<number,string>())
  const composer=useRef<HTMLTextAreaElement>(null)
  const chatHost=useRef<HTMLDivElement>(null)
  const toolsToggle=useRef<HTMLButtonElement>(null)
  const settingsToggle=useRef<HTMLButtonElement>(null)
  const openedSettingsRequest=useRef(0)
  const scopeControls=useRef<HTMLDivElement>(null)
  const authorizationSummary=useRef<HTMLElement>(null)
  const authorizationList=useRef<HTMLDivElement>(null)
  const authorizationBudget=useRef<HTMLDivElement>(null)
  const cliControls=useRef<HTMLDetailsElement>(null)
  const toolsPane=useRef<HTMLElement>(null)
  const toolsId=useId()
  const [toolsOpen,showTools]=useState(false)
  const log=useRef<HTMLDivElement>(null)
  const logPosition=useRef({top:0,atEnd:true})
  const focusLog=useRef(false)
  const [history, setHistory] = useState<GuideMessage[]>([])
  // The C6 identity is persisted by the workspace journal, not by a browser
  // preference. Historical display alone does not authorize a model call.
  const journal=useC6ChatJournal({path,token,enabled:scoped,workspaceIdentity,prompt,blocked:!!(accessScope||activeSkill||materialGrant)||profile?.configured!==true||mode==='skip',serviceStamp:JSON.stringify([profile?.revision,mode,model,endpoint,profile?.address]),revision:journalRevision,request:conversationRequest,
    onHistory:(turns:C6Turn[])=>{
      logPosition.current={top:0,atEnd:true}
      setHistory(turns.map(turn=>{
        const origin=turn.replyOrigin as ReplyOrigin|undefined,kind=String(turn.proposalKind??turn.kind??''),proposalId=typeof turn.proposalId==='string'?turn.proposalId:undefined
        return {question:turn.prompt,answer:turn.reply,...(origin&&typeof origin.replyId==='string'&&typeof origin.receipt==='string'?{origin,rawReply:turn.reply}:{}),...(kind==='domain'||kind==='planet'||kind==='propose_domain'?{domainProposalId:proposalId,domainMode:kind==='planet'?'planet' as const:undefined}:kind==='approval'||kind==='relation'||kind==='propose_changes'?{proposalId}:{})}
      }));setSavedNotes([]);setSavedSuggestions([]);previewNote(undefined);setCandidateTopic('');noteKeys.current.clear()
    },onConversationChanged:conversation=>{durable.select(conversation);request.current?.abort('conversation-changed');show('');setMaterialGrant(undefined);setActiveSkill(undefined);setAccessScope(undefined);setPaid(false);setAgentGrant(undefined);setTaskMode(false)}})
  const [settings, configure] = useState(false)
  useEffect(()=>{
    if (settingsRequest) {
      configure(true)
      if(scoped){showTools(true);setGrantToolsOpen(false)}
      if(!scoped)choose(current=>current==='skip'?'':current)
    }
  },[settingsRequest,scoped])
  const request = useRef<AbortController | null>(null)
  useEffect(()=>()=>request.current?.abort(),[])
  useLayoutEffect(()=>{
    const thread=log.current
    if(!thread||scoped&&(!guideVisible||toolsOpen))return
    thread.scrollTop=!scoped||logPosition.current.atEnd?thread.scrollHeight:logPosition.current.top
    if(focusLog.current){thread.focus({preventScroll:true});focusLog.current=false}
  },[history,scoped,toolsOpen,guideVisible])
  useEffect(()=>{
    if(!scoped||!guideVisible)return
    const panel=chatHost.current?.closest<HTMLElement>('.v2r-panel[data-panel-kind=guide]')
    const viewport=window.visualViewport
    if(!panel||!viewport)return
    const fitVisibleViewport=()=>{
      // The mobile keyboard can shrink only the visual viewport, leaving the
      // fixed drawer's layout viewport unchanged.
      const reduced=viewport.scale===1&&viewport.height<window.innerHeight-1
      panel.style.setProperty('--cg-chat-viewport-height',reduced?`${viewport.height}px`:'100dvh')
      panel.style.setProperty('--cg-chat-viewport-top',reduced?`${viewport.offsetTop}px`:'0px')
    }
    fitVisibleViewport()
    viewport.addEventListener('resize',fitVisibleViewport)
    viewport.addEventListener('scroll',fitVisibleViewport)
    return()=>{
      viewport.removeEventListener('resize',fitVisibleViewport)
      viewport.removeEventListener('scroll',fitVisibleViewport)
      panel.style.removeProperty('--cg-chat-viewport-height')
      panel.style.removeProperty('--cg-chat-viewport-top')
    }
  },[scoped,guideVisible])
  useLayoutEffect(()=>{
    if(!scoped||!guideVisible||!toolsOpen||!settingsRequest||openedSettingsRequest.current===settingsRequest)return
    openedSettingsRequest.current=settingsRequest
    focusTool(toolsPane.current,settingsToggle.current)
  },[scoped,guideVisible,toolsOpen,settingsRequest])
  useLayoutEffect(()=>{
    if(!scopeOpenRequest||!toolsOpen||!guideVisible)return
    focusTool(toolsPane.current,scopeControls.current?.querySelector('summary'))
    // The user may collapse and reopen tools to inspect other context. Do not
    // re-focus the old task just because the pane became visible again.
  },[scopeOpenRequest])
  useLayoutEffect(()=>{
    if(authorizationOpenRequest&&toolsOpen&&guideVisible)focusTool(toolsPane.current,authorizationSummary.current)
  },[authorizationOpenRequest])
  function rememberLogPosition(event:UIEvent<HTMLDivElement>){
    const {scrollTop,scrollHeight,clientHeight}=event.currentTarget
    if(clientHeight)logPosition.current={top:scrollTop,atEnd:scrollHeight-clientHeight-scrollTop<32}
  }
  function openTaskScope(){showTools(true);setGrantToolsOpen(true);requestScopeOpen(n=>n+1)}
  function openAuthorizationCenter(){showTools(true);setGrantToolsOpen(true);requestAuthorizationOpen(n=>n+1)}
  function openCliControls(){
    const controls=cliControls.current
    if(!controls)return
    controls.open=true
    focusTool(toolsPane.current,controls.querySelector('summary'))
  }
  function appendMessage(message:GuideMessage){
    logPosition.current.atEnd=true
    if(toolsOpen){focusLog.current=true;showTools(false)}
    setHistory(previous=>[...previous,message])
  }
  function handleChatEscape(event:KeyboardEvent<HTMLDivElement>){
    if(event.key!=='Escape'||event.defaultPrevented||!toolsOpen||busy||document.querySelector('dialog[open]'))return
    event.preventDefault()
    showTools(false)
    toolsToggle.current?.focus({preventScroll:true})
  }
  const [result, show] = useState('')
  const [items, list] = useState<{id:string, source:string, region:string, version:string, strict:boolean, excerpt:string}[]>([])
  const [id, pick] = useState("")
  const [allowed, allow] = useState(false)
  const item = items.find(i => i.id === id)
  const [ready, setReady] = useState(false)
  function applyProfile(value:GuideSettings){setProfile(value);choose(value.mode);address(value.endpoint);select(value.model);setReady(value.configured);setPaid(false);allow(false)}
  useEffect(()=>{if(!scoped||!path)return;const controller=new AbortController();setProfileError('');guideSettings(path,controller.signal).then(value=>{if(!controller.signal.aborted)applyProfile(value)}).catch(e=>{if(!controller.signal.aborted)setProfileError(e instanceof Error?e.message:'读取配置失败')});return()=>controller.abort()},[path,scoped,profileRetry])
  const service = mode === "local" ? endpoint : "online"
  useEffect(()=>{if(scoped){if(accessScope)show('服务配置已变更，旧资料任务与授权已失效；草稿保留。');setAccessScope(undefined);setMaterialGrant(undefined)}},[scoped,profile?.revision,mode,model,endpoint,profile?.address])
  useEffect(()=>{if(scoped)setMaterialGrant(undefined)},[scoped,prompt,accessScope?.id])
  const personal = usePersonalization(scoped?workspaceIdentity??path:path,service,model,prompt,scoped)
  useEffect(() => {
    allow(false)
    pick("")
    const controller=new AbortController();list([])
    if(!scoped&&(mode==='local'||mode==='online'))fetch('/api/materials'+scope,{signal:controller.signal}).then(r=>r.ok?r.json():[]).then(value=>{if(!controller.signal.aborted)list(value)}).catch(()=>{if(!controller.signal.aborted)list([])})
    return()=>controller.abort()
  }, [mode,ready,path,profile?.revision])
  useEffect(()=>{allow(false);setPaid(false)},[model,prompt,service])
  const [busy, wait] = useState(false)

  const [usage, report] = useState("")
  useEffect(() => {
    if (!busy && mode) fetch("/api/usage").then(r => r.ok ? r.json() : "用量不可用").then(report).catch(() => report("用量不可用"))
  }, [busy, mode])

  const routeUrl = '/api/v1/analogies'
  const [routes, listRoutes] = useState<(Analogy & {id:string, review?:{passed:boolean, reason:string, mechanism:string, boundary:string}})[]>()
  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    fetch(routeUrl, {signal:controller.signal, headers:{'X-Workspace':encodeURIComponent(path)}}).then(async response => {
      if (response.ok) listRoutes(await response.json())
    }).catch(()=>{if (!controller.signal.aborted) show('航线加载失败')})
    return ()=>controller.abort()
  }, [path,routeUrl])
  const [drafts, edit] = useState<Record<string,string>>({})
  const [failure, failed] = useState("")
  const [candidate, suggest] = useState<Analogy>()
  const [requirements, remember] = useState<string[]>([])
  const [topic, setTopic] = useState('')
  const [pending, clarify] = useState<{kind:'galaxy'|'structure',message:string}>()
  useEffect(()=>{
    setTopic('')
    clarify(undefined)
    if(!scoped){preview(undefined);setTree(undefined);remember([])}
  },[service,model])
  const naturalRecommendation=scoped?recommendationIntent(prompt):'none'
  const knowledgeMapIntent=scoped&&onOpenKnowledgeMap?g3KnowledgeMapIntent(prompt):'none'
  const asksRecall=scoped&&/上次.{0,16}(?:定了什么|目标|讨论|决定|说过|做了什么)|还有什么没做|回忆上次|你(?:还)?记得|我(?:以前|之前)的?学习目标/i.test(prompt)
  const pendingRetry=!!agentGrant&&retry.current?.grantId===agentGrant.receipt.id&&retry.current.body===prompt&&agentGrant.receipt.state==='active'&&agentGrant.receipt.expiresAt*1000>Date.now()
  const grantActive=scoped&&isAgentGrantActive(agentGrant,profile?.revision,accessScope?.id,journal.conversationId,pendingRetry)
  const directManaged=profile?.directManaged===true||agentGrant?.receipt.direct===true
  const grantChat=grantActive&&!!agentGrant?.approved.capabilities.includes('chat')
  const grantTask=grantActive&&agentGrant?.approved.purpose==='task'&&!!agentGrant.approved.capabilities.includes('skill-preview')&&!!accessScope&&!accessScope.parentId&&profile?.nativeTools==='supported'
  useEffect(()=>{if(agentGrant&&((agentGrant.approved.scopeId??null)!==(accessScope?.id??null)||profile?.revision!==undefined&&String(agentGrant.receipt.profileRevision)!==String(profile.revision)||agentGrant.approved.conversationId&&agentGrant.approved.conversationId!==journal.conversationId)){setAgentGrant(undefined);setTaskMode(false)}},[profile?.revision,accessScope?.id,journal.conversationId,agentGrant?.receipt.id])
  const directBoundary=useRef('');directBoundary.current=JSON.stringify([path,token,journal.conversationId,workspaceIdentity])
  const directEpoch=useRef(0)
  useEffect(()=>{if(!scoped||!path||!profile?.configured)return
    const ctrl=new AbortController(),stamp=directBoundary.current,epoch=directEpoch.current
    const refresh=()=>void directSession({path,token,signal:ctrl.signal},journal.conversationId).then(d=>{
      if(ctrl.signal.aborted||stamp!==directBoundary.current||epoch!==directEpoch.current)return
      setDirectId(d.grant?.receipt.id)
      if(!d.preparing&&d.scope&&d.grant?.receipt.state==='active'){setAccessScope(d.scope);setAgentGrant(d.grant);setTaskMode(d.grant.approved.purpose==='task')}
      if(!d.grant)setAgentGrant(v=>v?.receipt.direct?undefined:v)
    }).catch(()=>{/* Offline status makes no external call. */})
    refresh();const check=()=>{if(document.visibilityState==='visible')refresh()};window.addEventListener('focus',check);const tick=window.setInterval(check,60000)
    return()=>{ctrl.abort();window.removeEventListener('focus',check);window.clearInterval(tick)}
  },[scoped,path,token,profile?.configured,profile?.revision,journal.conversationId])
  async function enableDirect(settings:GuideSettings){
    if(!path||typeof settings.revision!=='number')throw Error('请先保存此工作区的模型配置。')
    if(directFee!==''&&(!/^\d+$/.test(directFee)||!Number.isSafeInteger(+directFee)||+directFee>100000000))throw Error('费用上限须为 0 至 100000000 的整数（分）；未发起请求。')
    const prior=agentGrant?.approved.maxFeeCents
    if(agentGrant?.receipt.state==='active'&&prior!=null&&(directFee===''||+directFee>prior))throw Error('已有授权设置了更低的金额上限，请保留该限制或先明确撤销旧授权。')
    const stamp=directBoundary.current,epoch=++directEpoch.current,submittedFee=directFee
    let d:Awaited<ReturnType<typeof directSession>>
    try{d=await directSession({path,token},journal.conversationId,{enableId:crypto.randomUUID(),previousId:directId,...(settings.directFeeCap!=null?{previousFeeCap:settings.directFeeCap}:{}),expectedRevision:settings.revision,allowPaid:settings.mode==='online',maxFeeCents:submittedFee===''?null:+submittedFee})}
    catch(error){
      // Admission can persist a finite cap before rejecting unknown price. The
      // initial settings-save response may still carry the older (empty) cap.
      // Read the authoritative saved value before presenting the same error.
      if(stamp===directBoundary.current&&epoch===directEpoch.current){
        setDirectFee(submittedFee)
        try{
          const saved=await guideSettings(path)
          if(stamp===directBoundary.current&&epoch===directEpoch.current&&saved.revision===settings.revision){
            applyProfile(saved);setDirectFee(saved.directFeeCap==null?submittedFee:String(saved.directFeeCap))
          }
        }catch{/* Preserve the submitted input and original error if refresh fails. */}
      }
      throw error
    }
    if(stamp!==directBoundary.current)throw Error('当前会话已变化，未采用旧授权。')
    if(d.preparing||!d.scope||!d.grant||d.grant.receipt.state!=='active')throw Error('未取得可用授权，请刷新状态。')
    const fresh=await guideSettings(path)
    if(stamp!==directBoundary.current||fresh.revision!==settings.revision)throw Error('配置已变化，旧授权不能使用。')
    applyProfile(fresh);setDirectId(d.grant.receipt.id);setAccessScope(d.scope);setAgentGrant(d.grant);setTaskMode(d.grant.approved.purpose==='task')
    configure(false);showTools(false);show(d.grant.approved.purpose==='task'?'直接向导已启用。输入你的请求即可。':'此模型可用于普通对话，但未通过原生工具测试，不能建星或拓展。')
  }
  function changeGrant(value:AgentGrantBinding|undefined){if(value?.receipt.id!==agentGrant?.receipt.id)setTaskMode(value?.approved.purpose==='task'&&value.receipt.state==='active');setAgentGrant(value)}
  async function refreshAgentBudget(current:AgentGrantBinding){if(!path)return;try{const next=await queryAgentGrant({path,token},current);setAgentGrant(old=>old?.receipt.id===next.receipt.id?next:old)}catch{/* Server will still reject future calls; no local replenishment. */}}
  useEffect(()=>{if(guideVisible&&scoped&&agentGrant)void refreshAgentBudget(agentGrant)},[guideVisible,scoped,agentGrant?.receipt.id])
  async function revokeInFlight(){if(!path||!agentGrant)return;try{const current=await queryAgentGrant({path,token},agentGrant);const result=await revokeAgentGrant({path,token},current);setAgentGrant(old=>old?.receipt.id===result.receipt.id?result:old);request.current?.abort('cancel');show('会话授权已撤销，已停止等待；已经发送的调用仍可能计费。')}catch(e){show(e instanceof Error?e.message:'未确认撤销，仍可停止等待。')}}
  async function send(test: boolean, galaxy=false, structure=false, longTerm=false, analogy=false, proposalMode=false,domainMode?:'planet'|'domain') {

    if(scoped&&journal.busy)return show('请等待会话或记忆操作结束后再发送。')
    if(scoped&&journal.conversationId&&!Number.isInteger(journal.conversationVersion))return show('当前会话记录版本尚未核对，请重开会话；草稿保留。')
    const sentDraft=durable.capture();let responseDraft:C6DraftState|undefined
    const sameContext=()=>!scoped||durable.capture().context===sentDraft.context
    const clearSent=()=>{retry.current=undefined;if(scoped)durable.complete(sentDraft,responseDraft);else legacyDraft('')}
    const retryKey=(route:string,grant:string,body:string)=>{const binding=JSON.stringify([route,grant,sentDraft.key,body]);if(retry.current?.binding!==binding)retry.current={binding,key:crypto.randomUUID(),grantId:grant,body};return retry.current.key}
    const ordinary = !test && !galaxy && !structure && !longTerm && !analogy
    const explicitSkill=scoped&&activeSkill&&prompt.includes(activeSkill.selector)?activeSkill:undefined
    const chatGrant=ordinary&&!proposalMode&&!domainMode&&!explicitSkill&&!journal.grant&&grantChat?agentGrant:undefined
    const intent = ordinary && path && !explicitSkill && !proposalMode && !domainMode ? guideIntent(prompt) : 'chat'
    if(scoped&&directManaged&&externalMode==='builtin'&&!grantActive&&!(ordinary&&intent==='lookup')){
      showTools(true);setGrantToolsOpen(false);configure(true);return show('请在 AI 服务设置启用向导后发送。原输入保留。')
    }
    function answer(text:string,provenance?:{rawReply:string;origin:ReplyOrigin}) {
      if(!sameContext())return
      appendMessage({question:prompt,answer:text,...provenance})
      show('')
      clearSent()
      allow(false)
    }
    if(scoped&&ordinary&&intent==='review'&&onOpenAssessment&&!explicitSkill&&!proposalMode&&!domainMode&&!materialGrant&&!journal.grant){appendMessage({question:prompt,answer:'可以从当前待复习的知识点开始。提交成功不等于核验通过。正式复习将根据你的实际作答给出结果；需要资料或模型授权时会说明。',reviewEntry:true});clearSent();show('');return}
    // The explicit CLI choice routes this same composer to its independently
    // authorized task; no native model is invoked and no implicit materials
    // are copied. Only a real queued receipt completes the durable draft.
    if(scoped&&externalMode!=='builtin'){
      if(!ordinary||proposalMode||domainMode){showTools(true);return show('外接 CLI 使用独立工作授权。切回内置助手后才能执行此内置操作。')}
      if(!externalReady||!externalAgent.current){showTools(true);return show('外接 CLI 尚未取得就绪与当前任务授权；未调用。')}
      if(activeSkill||materialGrant||journal.grant||personal.context.memories.length)return show('外接 CLI 只使用当前明确任务与范围，请先取消其他 Skill、片段和记忆授权。')
      const host=externalAgent.current
      wait(true);showTools(true);show('正在提交已授权的外接 CLI 任务…')
      try{
        if(!await durable.prepare(sentDraft)||!sameContext())return show('输入或会话已变化；原草稿保留，未启动。')
        const accepted=await host.start(prompt)
        if(!sameContext())return
        if(!accepted)return show('未取得实际排队回执，原草稿保留；请在工具与设置核对。')
        appendMessage({question:prompt,answer:isManualCliMode(externalMode)?'本地临时 MCP 端点已建立。请在工具与设置按步骤自行运行 CLI。知穹未启动外部程序；候选尚未批准为正式知识。':'外接 CLI 已取得真实排队回执，查看工具与设置中的任务进展。候选尚未批准为正式知识。'})
        clearSent();show(isManualCliMode(externalMode)?'已建立本地临时端点；等待你自行运行 CLI。':'已取得实际排队回执；可以查看任务状态。')
      }catch{if(sameContext())show('外接 CLI 启动未确认，原草稿保留；请核对任务授权，不要重复启动。')}
      finally{wait(false)}return
    }
    // Once the user chooses a real authorized execution mode the model, not
    // front-end keyword routing, selects the permitted native product tool.
    if(scoped&&ordinary&&!proposalMode&&!domainMode&&!explicitSkill&&agentGrant?.approved.purpose==='task'){
      if(!grantTask||!agentGrant||!accessScope||!path){showTools(true);setGrantToolsOpen(true);return show('工作执行授权已失效、额度耗尽或范围变化。请重新核对授权，未调用模型。')}
      if(!agentGrant.receipt.direct&&(activeSkill||materialGrant||journal.grant||personal.context.memories.length))return show('工作执行只使用当前明确任务范围与指令；请先取消其他 Skill、片段和记忆授权。')
      const current=agentGrant,controller=new AbortController();request.current=controller;wait(true);show('向导正在处理…')
      const timer=window.setTimeout(()=>controller.abort(),65000)
      try{
        if(!await durable.prepare(sentDraft)||controller.signal.aborted)return show('输入或会话已变化，原草稿保留，未调用产品工具。')
        const result=await previewAgentAction({path,token,signal:controller.signal},{scopeId:accessScope.id,grantId:current.receipt.id,...(journal.conversationId?{conversationId:journal.conversationId}:{}),prompt,timeoutSeconds:30,requestKey:retryKey('action',current.receipt.id,prompt)})
        if(controller.signal.aborted||!sameContext())return
        if(result.kind==='domain-preview'&&result.domainProposal){const proposal=result.domainProposal,mode=proposal.mode==='planet'?'planet':'domain';appendMessage({question:prompt,answer:`实际工具已生成${mode==='planet'?'建星':'建域'}预览 v${proposal.version}：${proposal.title}。请查看具体差异后决定，尚未执行正式写入。`,domainProposalId:proposal.proposalId,domainMode:mode});show('建造方案已就绪。');clearSent();onOpenDomain?.({proposalId:proposal.proposalId,initialMode:mode})}
        else if(result.kind==='knowledge-expansion-preview'&&result.analysisPreview&&result.expansionInput&&current.receipt.direct){
          const access={path,token,signal:controller.signal},preview=result.analysisPreview
          show('正在生成候选知识图…')
          let task=await startC5(access,preview)
          while(task.status==='running'&&!controller.signal.aborted&&sameContext()){await new Promise(resolve=>window.setTimeout(resolve,350));task=await readC5(access,task.id)}
          if(!sameContext()||controller.signal.aborted)return
          if(task.status!=='ready')throw Error('候选知识图尚未生成成功，请在任务记录中查看；没有写入正式星图。')
          const graph=await mergeKnowledgeExpansion(access,task,preview.graphId)
          if(!sameContext()||controller.signal.aborted)return
          const target={scopeId:accessScope.id,grantId:current.receipt.id,graphId:graph.id,goal:graph.goal,version:graph.version}
          appendMessage({question:prompt,answer:'已生成 '+graph.nodes.length+' 个知识候选和 '+graph.edges.length+' 条关系。选择感兴趣的知识后再加入你的星图。',mapTarget:target});clearSent();show('候选图已就绪，尚未写入个人星图。');onOpenKnowledgeMap?.(target)
        } else if(result.kind==='knowledge-expansion-preview'&&result.analysisPreview&&result.expansionInput){const target:G3KnowledgeMapTarget={scopeId:accessScope.id,grantId:current.receipt.id,preparedExpansion:result.analysisPreview,expansionInput:result.expansionInput};appendMessage({question:prompt,answer:`实际工具已准备知识拓展（图版本 ${result.analysisPreview.version}）。核对目标与剩余授权后即可实际生成候选图。`,mapTarget:target});show('已取得实际知识拓展工具预览。');clearSent()}
        else if(result.kind==='route-draft'&&result.routeDraft){setAgentRoute({draft:result.routeDraft,key:crypto.randomUUID(),context:sentDraft.context});answer('路线已拟好，可以直接保存，也可以先改阶段或日期。')}
        else if(result.kind==='plan-preview'&&result.planPreview){setAgentPlan({value:result.planPreview,key:crypto.randomUUID(),context:sentDraft.context});answer('已生成真实排程预览，请查看差异后决定，不会自动修改计划。')}
        else {answer(result.message||'工具需要你进一步明确任务目标；没有生成正式知识。')}
      }catch(e){if(sameContext())show(controller.signal.aborted?'已停止等待；已发送的模型调用可能产生费用，未自动批准。':e instanceof Error?e.message:'工具执行未取得真实回执，草稿保留。')}
      finally{window.clearTimeout(timer);request.current=null;wait(false);void refreshAgentBudget(current)}return
    }
    if(scoped&&ordinary&&!explicitSkill&&!domainMode&&!proposalMode&&agentGrant?.receipt.direct&&agentGrant.approved.purpose==='conversation'&&(knowledgeMapIntent==='generate'||['planet','domain','analysis','study'].includes(naturalRecommendation)))return show('此服务仅支持普通对话；建星和知识拓展需要支持原生工具调用的模型。未发起请求。')
    // Only surface an authorization affordance here; this hint never selects
    // or executes a model tool, and it never expands the parent scope.
    if(scoped&&ordinary&&!proposalMode&&!domainMode&&!explicitSkill&&profile?.configured&&profile.nativeTools==='supported'&&externalMode==='builtin'&&(knowledgeMapIntent==='generate'||['planet','domain','analysis','study'].includes(naturalRecommendation))){
      showTools(true);setGrantToolsOpen(false);configure(true);return show('请在 AI 服务配置中启用直接向导。原输入保留。')
    }
    if(ordinary&&asksRecall&&!proposalMode&&!domainMode&&!activeSkill){
      if(accessScope||materialGrant)return show('当前资料任务已有独立范围；请先退出任务，再向本地记忆询问跨会话历史。')
      wait(true);try{answer(await journal.recallPrompt(prompt))}catch(e){show(e instanceof Error?e.message:'本地回忆读取失败。')}finally{journal.resetGrant();wait(false)};return
    }
    if(scoped&&ordinary&&!proposalMode&&!domainMode&&knowledgeMapIntent!=='none'&&onOpenKnowledgeMap){
      if(activeSkill||materialGrant||journal.grant)return show('本次知识拓展图只发送明确目标与焦点。请先解除其他 Skill、片段或记忆授权，再打开独立预览；未调用模型。')
      onOpenKnowledgeMap({...(accessScope&&!accessScope.parentId?{scopeId:accessScope.id}:{}),...(knowledgeMapIntent==='generate'?{goal:prompt.trim()}:{})})
      return show('已打开 AI 知识拓展图。请选择真实范围、目标和预算，并查看独立外发预览；未调用模型或写入知识，原草稿保留。')
    }
    if(scoped&&ordinary&&!proposalMode&&!domainMode&&!explicitSkill&&naturalRecommendation!=='none'){
      if(naturalRecommendation==='clarify')return show('请明确这次希望建立、分析或规划的具体对象；未调用模型，也未创建候选。')
      showTools(true)
      return show('已按这次请求发现相关 Skill；请先审阅推荐、明确加载并建立当前任务范围，然后使用对应操作。未调用模型。')
    }
    if(scoped&&explicitSkill?.recommendedMode){
      if(!accessScope){openTaskScope();return show('请先明确建立本次任务范围；未调用模型或生成提案。')}
      if(!proposalMode&&!domainMode&&explicitSkill.recommendedMode!=='study'){showTools(true);return show('请使用当前推荐的独立候选操作按钮；普通发送不替代本次明确行动确认。')}
      if(domainMode&&domainMode!==explicitSkill.recommendedMode||proposalMode&&explicitSkill.recommendedMode!=='relation')return show('本次推荐目标已变化，请重新加载对应 Skill。')
    }
    if(scoped&&journal.grant&&(proposalMode||domainMode||test||!ordinary||intent!=='chat'||accessScope||activeSkill||materialGrant))return show('记忆授权仅限当前普通消息，不能与工具任务、派生提示或其他资料授权合并。')
    if(proposalMode&&(!canPropose||!explicitSkill||personal.context.memories.length||materialGrant))return show('请在已授权的父任务中明确选择关系 Skill；不能把其他记忆或资料合并发送。')
    if(domainMode&&(!canProposeDomain||!explicitSkill||personal.context.memories.length||materialGrant||domainMode==='domain'&&!domainSkill))return show('请明确选择有对应能力且已授权的父任务 Skill；其他记忆和资料不能合并发送。')
    if (ordinary && intent!=='chat') clarify(undefined)
    if (intent==='inspect') return answer(scoped?'可在向导工具与设置的统一建议区查看、暂缓和忽略已有建议。打开巡检与建议可明确开始检查；离线不会自动调用模型。':'自动巡检尚未接入，请在更多工具中查看维护功能。')
    if (intent==='review') return answer('对话复习尚未接入，请打开复习面板。')
    if (intent==='clarify') return answer('你想对哪个知识点做什么？')
    if (intent==='revise' && !plan && !tree) return answer('要修改哪份方案？请先生成预览。')
    if (intent==='structure' && /注意/.test(prompt) && !/心理学|机器学习|人工智能|Transformer|深度学习/i.test(prompt)) {
      clarify({kind:'structure',message:prompt})
      return answer('你说的注意是心理学还是机器学习中的概念？')
    }
    if (intent==='galaxy' && /^(我?想学(习)?|创建|新建)(一个)?(星系|人工智能)?[。！!]*$/.test(prompt.trim())) {
      clarify({kind:'galaxy',message:prompt})
      return answer('你希望从哪个具体概念或项目开始？')
    }
    if(scoped&&accessScope&&personal.context.memories.length)return show('资料任务只使用明确批准的原始片段，不能继承其他记忆。请取消本次记忆勾选。')
    if(explicitSkill&&(personal.context.memories.length||allowed&&item||materialGrant))return show('Skill 不自动获准使用记忆或资料；请取消勾选后重试。')
    if(scoped&&materialGrant&&(materialGrant.scopeId!==accessScope?.id||materialGrant.purpose!==prompt||!ordinary||intent!=='chat'))return show('资料授权仅限已预览的本次原消息与任务。请撤销或重新预览后重试。')
    if(scoped&&intent!=='lookup'&&mode==='skip')return show('当前仅离线；草稿仍保留。可配置服务或使用本地检索。')
    if(scoped&&intent!=='lookup'&&mode==='online'&&!paid&&!chatGrant){showTools(true);setGrantToolsOpen(false);configure(true);return show('请在 AI 服务配置中启用直接向导。未发送在线调用。')}
    if (intent!=='lookup' && mode==='online' && !ready) return show(t('请先保存 API 配置'))
    const continuation = ordinary && intent==='chat'&&!proposalMode&&!domainMode ? pending : undefined
    const ordinal = intent==='revise' && prompt.match(/第([一二三四五六七八九十\d]+)项/)
    const index = ordinal ? (/^\d+$/.test(ordinal[1]) ? Number(ordinal[1])-1 : '一二三四五六七八'.split('').indexOf(ordinal[1])) : -1
    if (ordinal && !plan?.branches[index]) return answer('请指定星系预览中已有的分支序号。')
    galaxy ||= intent==='galaxy' || continuation?.kind==='galaxy' || (intent==='revise' && !!plan)
    structure ||= intent==='structure' || continuation?.kind==='structure' || (intent==='revise' && !!tree)
    const input = intent==='revise' ? JSON.stringify({requirements,plan,tree,message:prompt})
      : continuation ? continuation.message+'\n补充：'+prompt : prompt
    wait(true)
    show('正在连接…')
    const controller = new AbortController()
    request.current = controller
    const timer = window.setTimeout(()=>controller.abort(),35000)
    try {
      if (intent==='lookup' && path) {
        const result = await fetch('/api/v2/retrieve',{
          method:'POST', signal:controller.signal,
          headers:{'Content-Type':'application/json','X-Workspace':encodeURIComponent(path),'X-Session':token},
          body:JSON.stringify({path,query:prompt,...(scoped&&accessScope?{scopeId:accessScope.id}:{})})
        })
        if (!result.ok) return show('本地检索不可用，请重试')
        const data = await result.json()
        if (typeof data.answer!=='string') throw Error()
        if (!controller.signal.aborted) answer(data.answer)
        return
      }
      const resolved = test||scoped ? model : personal.resolve(analogy?'类比发现':longTerm?'目标提取':structure?'知识结构':galaxy?'星系规划':'对话')
      const outgoing = proposalMode||domainMode ? prompt : test ? 'Reply OK' : analogy ?
            '发现输入概念的一条跨领域类比，不可视为等价。只输出 JSON {"target":"另一领域的概念，最多80字","shared":"共同机制","difference":"具体差异","limit":"类比失效条件"}。输入：'+prompt : longTerm ?
            '从用户消息提取长期目标，仅返回 JSON。types 为考试、实践、知识、能力、探索的多选数组，scope 范围，deadline 期限 YYYY-MM-DD，budget 时间预算，outcome 可验证成果。未知字段省略，禁止推测。消息：' + prompt : structure ?
            '为知识补齐从最上层到输入概念的归属路径及直属下游，名称唯一，合计最多16项。仅输出 JSON，示例 {"path":["人工智能","机器学习","深度学习","注意力机制"],"children":["Query","Key","Value"]}。输入：'+input : galaxy ?
            '与用户规划一个星系。discussion 讨论定义、相关性、范围、发展路径和连接。分支按重要性排序，1至8个，每个名称不超过80字。只输出 JSON {"name":"名称","discussion":"讨论","branches":["重点分支"]}。用户需求：' + input :
            explicitSkill||materialGrant||journal.grant||scoped?prompt:mode==='local' && topic && /它|这个|那个|刚才|上面|继续说/.test(prompt)
              ? JSON.stringify({previousQuestion:topic,message:prompt}) : prompt
      const grant=!scoped&&!test&&allowed&&item?{purpose:outgoing,grant:{id,version:item.version,region:item.region,service,model:resolved,purpose:outgoing}}:{}
      const selectedSkill=explicitSkill
      if(scoped&&journal.grant&&outgoing!==prompt)return show('实际发送内容与本次记忆授权不同；请重新授权。')
      if(scoped&&materialGrant&&materialGrant.purpose!==outgoing)return show('实际发送内容与本次授权预览不同，请撤销资料授权后重试。')
      if(scoped&&!test&&!await durable.prepare(sentDraft))return show('输入或会话已变化，保留当前草稿，请重新发送。')
      if(controller.signal.aborted)return
      const response = await fetch(scoped?'/api/v2/guide/chat':'/api/chat'+scope, {
        method:'POST',signal:controller.signal,headers:{'Content-Type':'application/json','X-Session':token},
        body:JSON.stringify(scoped?{path,prompt:outgoing,...(chatGrant?.receipt.direct?{}:personal.context),...(accessScope?{scopeId:accessScope.id}:{}),...(materialGrant&&!chatGrant?.receipt.direct?{materialGrant:materialGrant.grantToken}:{}),...(chatGrant?{grantId:chatGrant.receipt.id,requestKey:retryKey('chat',chatGrant.receipt.id,outgoing)}:mode==='online'&&paid?{allowPaid:true}:{}),
          ...(journal.conversationId?{conversationId:journal.conversationId,...(Number.isInteger(journal.conversationVersion)?{conversationVersion:journal.conversationVersion}:{})}:{}),...(journal.recording==='allow'&&sentDraft.editId?{draftEditId:sentDraft.editId}:{}),...(journal.grant?{memoryGrant:journal.grant}:{}),...(selectedSkill?{skillId:selectedSkill.id,skillVersion:selectedSkill.version}:{}),...(proposalMode?{proposalMode:true}:{}),...(domainMode?{domainMode}:{})}:
          {mode,endpoint,model:resolved,prompt:outgoing,...(!test&&personal.context),...grant})
      })
      if (controller.signal.aborted) return
      if (response.status === 429) {const data=scoped?await response.json().catch(()=>null):null;return show(typeof data?.detail==='string'?data.detail:"预算不足或费用未知，已停止调用")}
      if ([408,504].includes(response.status)) return show(t('连接超时，请重试'))
      if(!response.ok){if(scoped){const data=await response.json().catch(()=>null);return show(typeof data?.detail==='string'?data.detail:typeof data?.detail?.message==='string'?data.detail.message:'请求失败，请检查配置后重试。')}throw Error()}
      const {reply,toolReceipt,followup,skill:returnedSkill,replyOrigin,proposal,domainProposal,draftState}=await response.json();responseDraft=draftState
      if (controller.signal.aborted||!sameContext()) return
      if (typeof reply!=='string' || !reply.trim()) return show('回复格式无效，请重试')
      const provenance=scoped&&typeof replyOrigin?.replyId==='string'&&typeof replyOrigin?.receipt==='string'?{rawReply:reply,origin:{replyId:replyOrigin.replyId,receipt:replyOrigin.receipt}}:undefined
      if(!scoped){localStorage.setItem('ai-mode',mode);localStorage.setItem('ai-model',model);if(mode==='local')localStorage.setItem('ai-address',endpoint)}
      if(scoped&&selectedSkill&&domainMode){
        if(toolReceipt?.tool!=='propose_domain'||typeof toolReceipt.callId!=='string'||!toolReceipt.callId||toolReceipt.status!=='preview-only'||toolReceipt.confirmationRequired!==true||toolReceipt.writesPerformed!==0||
          followup!==true||returnedSkill?.id!==selectedSkill.id||returnedSkill?.version!==selectedSkill.version||toolReceipt.skillId!==selectedSkill.id||toolReceipt.skillVersion!==selectedSkill.version||
          typeof domainProposal?.proposalId!=='string'||!domainProposal.proposalId||domainProposal.origin!=='native'||domainProposal.scopeId!==accessScope?.id||domainProposal.mode!==domainMode||
          toolReceipt.proposalId!==domainProposal.proposalId||!Number.isInteger(domainProposal.version)||toolReceipt.version!==domainProposal.version){
          return show('未取得同一任务的完整原生建域候选回执，草稿保留。')
        }
        appendMessage({question:prompt,answer:reply,...provenance,domainProposalId:domainProposal.proposalId,domainMode})
        show(domainMode==='planet'?'已生成建星候选；普通建星仅落地目标星球及必要上层。':'已生成建域候选，尚未收录任何知识；可逐项审阅。')
        setActiveSkill(undefined);clearSent();return
      }
      if(scoped&&selectedSkill&&proposalMode){
        if(toolReceipt?.tool!=='propose_changes'||typeof toolReceipt.callId!=='string'||!toolReceipt.callId||toolReceipt.status!=='preview-only'||toolReceipt.confirmationRequired!==true||toolReceipt.writesPerformed!==0||
          followup!==true||returnedSkill?.id!==selectedSkill.id||returnedSkill?.version!==selectedSkill.version||toolReceipt.skillId!==selectedSkill.id||toolReceipt.skillVersion!==selectedSkill.version||
          typeof proposal?.proposalId!=='string'||!proposal.proposalId||proposal.origin!=='native'||proposal.scopeId!==accessScope?.id||
          toolReceipt.proposalId!==proposal.proposalId||!Number.isInteger(proposal.version)||toolReceipt.version!==proposal.version){
          return show('未取得同一任务的完整原生候选回执，草稿保留。')
        }
        appendMessage({question:prompt,answer:reply,...provenance,proposalId:proposal.proposalId})
        show('已完成候选预览，未写入关系。请审阅分项差异。')
        setActiveSkill(undefined);clearSent();return
      }
      if(scoped&&selectedSkill){
        if(!toolReceipt||toolReceipt.status!=='preview-only'||toolReceipt.tool!=='inspect_scope'||typeof toolReceipt.callId!=='string'||toolReceipt.confirmationRequired!==true||!followup||returnedSkill?.id!==selectedSkill.id||returnedSkill?.version!==selectedSkill.version)return show('未取得完整原生工具调用回执，草稿保留。')
        answer(reply+'\n\n只读工具回执：'+toolReceipt.tool+' · '+toolReceipt.callId+'；已收到后续模型回复。仅候选预览，未创建知识或关系。',provenance);setActiveSkill(undefined);return
      }
      if (analogy) {
        try { suggest(parseAnalogy(prompt.trim(),reply)) }
        catch { return show('类比格式无效，请重试') }
        return show('')
      }
      if (longTerm) {
        try { interview(extractGoal(reply)) }
        catch { return show('目标格式无效，请重试') }
        show('')
        clearSent()
        return
      }
      if (structure) {
        try { setTree(parseStructure(reply)); advance(n=>n+1); preview(undefined) }
        catch { return show('结构格式无效，请重试') }
        remember(intent==='revise'?[...requirements,prompt]:[input])
        clarify(undefined)
        answer('已生成结构预览，尚未导入。')
        return
      }
      if (galaxy) {
        try {
          const next = parsePlan(reply)
          if (ordinal && plan) {
            const replacement = next.branches[index]
            if (!replacement || plan.branches.includes(replacement)) throw Error()
            preview({...plan, branches:plan.branches.map((name,i)=>i===index?replacement:name)})
          } else { preview(next); advance(n=>n+1) }
          remember(intent==='revise'?[...requirements,prompt]:[input])
          setTree(undefined)
          clarify(undefined)
        }
        catch { return show('方案格式无效，请重试') }
        answer('已生成星系预览，尚未导入。')
        return
      }
      configure(false)
      if (test) return show(t('连接成功'))
      if (mode==='local' && outgoing===prompt) setTopic(prompt)
      appendMessage({question:prompt,answer:reply,...provenance})
      show('')
      clearSent()
    } catch (error) {
      if(sameContext())show(controller.signal.aborted || (error instanceof DOMException && error.name==='TimeoutError')
        ? t('连接超时，请重试') : t('连接失败，请检查服务和模型后重试'))
    } finally {
      window.clearTimeout(timer)
      if (controller.signal.aborted&&sameContext()&&controller.signal.reason!=='conversation-changed') show(controller.signal.reason==='cancel'?'已取消发送':t('连接超时，请重试'))
      request.current = null
      if(scoped&&sameContext()){setMaterialGrant(undefined);journal.resetGrant();refreshAccess(r=>r+1)}
      if(chatGrant)void refreshAgentBudget(chatGrant)
      personal.reset()
      allow(false)
      setPaid(false)
      wait(false)
    }
  }

  const enabled = mode==='local' || mode==='online'
  const configured = enabled && !!model.trim() && (scoped?!!profile?.configured:(mode==='local'||ready))
  const relationSkill=scoped&&!!onOpenProposal&&!!activeSkill?.capabilities.includes('create_relation')&&prompt.includes(activeSkill.selector)&&(!activeSkill.recommendedMode||activeSkill.recommendedMode==='relation')
  const analysisSkill=scoped&&!!onOpenAnalysis&&!!activeSkill?.capabilities.includes('analyze_candidates')&&prompt.includes(activeSkill.selector)&&(!activeSkill.recommendedMode||activeSkill.recommendedMode==='analysis')
  const canOpenAnalysis=!!(analysisSkill&&configured&&profile?.nativeTools==='supported'&&accessScope&&!accessScope.parentId&&prompt.trim()&&durable.loaded)
  const planetSkill=scoped&&!!onOpenDomain&&!!activeSkill?.capabilities.includes('create_planet')&&prompt.includes(activeSkill.selector)&&(!activeSkill.recommendedMode||activeSkill.recommendedMode==='planet'||activeSkill.recommendedMode==='domain')
  const domainSkill=planetSkill&&!!activeSkill?.capabilities.includes('create_knowledge')&&(!activeSkill.recommendedMode||activeSkill.recommendedMode==='domain')
  const canProposeDomain=!!(planetSkill&&configured&&profile?.nativeTools==='supported'&&accessScope&&!accessScope.parentId&&accessScope.changeActions?.includes('domain')&&prompt.trim()&&durable.loaded&&(mode!=='online'||paid))
  const canPropose=!!(relationSkill&&configured&&profile?.nativeTools==='supported'&&accessScope&&!accessScope.parentId&&accessScope.changeActions?.includes('relation')&&prompt.trim()&&durable.loaded&&(mode!=='online'||paid))
  const localAction = path && !(scoped&&activeSkill&&prompt.includes(activeSkill.selector))&&(asksRecall||knowledgeMapIntent!=='none'||naturalRecommendation!=='none'||['lookup','inspect','review','clarify'].includes(guideIntent(prompt)))
  useEffect(()=>{if(activeSkill&&!prompt.includes(activeSkill.selector))setActiveSkill(undefined)},[prompt,activeSkill])
  const stripRecommended=(value:string,selector:string)=>value.replace(selector,'').trimEnd()
  function changePrompt(value:string){
    if(activeSkill?.recommendedMode){
      const original=stripRecommended(value,activeSkill.selector)
      if(recommendationIntent(original)!==activeSkill.recommendedMode){
        setActiveSkill(undefined);draft(original);show('请求目标已变化，旧推荐 Skill 已解除。请重新选择当前实际推荐。');return
      }
    }
    draft(value)
  }
  function cancelSkill(){if(activeSkill?.recommendedMode)draft(stripRecommended(prompt,activeSkill.selector));setActiveSkill(undefined)}
  const invokeSkill=(text:string,skill?:{id:string,version:number,capabilities:string[]},recommendedMode?:RecommendedMode)=>{
    const field=composer.current
    const original=recommendedMode&&activeSkill?.recommendedMode?stripRecommended(prompt,activeSkill.selector):prompt
    const start=recommendedMode?original.length:field?.selectionStart??original.length,end=recommendedMode?start:field?.selectionEnd??start
    const prefix=original.slice(0,start),suffix=original.slice(end),insertion=(prefix&&!/\s$/.test(prefix)?' ':'')+text.trim()+' '
    draft(prefix+insertion+suffix);if(skill){setActiveSkill({...skill,selector:text.trim(),recommendedMode});personal.reset();allow(false);pick('');if(recommendedMode)openTaskScope()}
    requestAnimationFrame(()=>{if(!recommendedMode)field?.focus({preventScroll:true});field?.setSelectionRange(prefix.length+insertion.length,prefix.length+insertion.length)})
  }
  async function saveAINote(index:number){
    const message=history[index]
    if(!path||busy||savedNotes.includes(index)||!message?.origin||typeof message.rawReply!=='string')return;wait(true);show('')
    try{let key=noteKeys.current.get(index);if(!key){key=crypto.randomUUID();noteKeys.current.set(index,key)}
      const res=await fetch('/api/v2/guide/ai-note',{method:'POST',headers:{'Content-Type':'application/json','X-Session':token,'Idempotency-Key':key},body:JSON.stringify({path,body:message.rawReply,replyId:message.origin.replyId,receipt:message.origin.receipt,...(candidateTopic.trim()?{candidateTopic:candidateTopic.trim()}: {})})})
      if(!res.ok){const result=await res.json().catch(()=>null);throw Error(typeof result?.detail==='string'?result.detail:'保存 AI 笔记失败，回复保留。')}
      const note=await res.json();if(note?.metadata?.kind!=='ai'||note.metadata.replyId!==message.origin.replyId||!note.id)throw Error('原文来源确认失败，回复保留。')
      setSavedNotes(old=>[...old,index]);previewNote(undefined);setCandidateTopic('');onNotesChanged?.();show('已另存 AI 笔记，未自动归类或建立知识关系。')
    }catch(e){show(e instanceof Error?e.message:'保存 AI 笔记失败，回复保留。')}finally{wait(false)}
  }
  async function saveSuggestion(index:number){
    if(!path||busy||savedSuggestions.includes(index)||!history[index])return;wait(true);show('')
    try{await addSuggestion(token,path,history[index].answer,'向导回复');setSavedSuggestions(old=>[...old,index]);show('已记录到统一建议区，可在向导工具或设置中查看。')}
    catch{show('保存建议失败，回复保留。')}finally{wait(false)}
  }
  const legacySettings = !enabled ? mode==='skip'
      ? <button onClick={() => choose('')}>{t('配置 AI')}</button>
      : <div className="guide-options">
        <p>{t('先写下问题，选择服务后即可发送。')}</p>
        <button onClick={() => {configure(true); choose('online')}}>{t('在线 API')}</button>
        <button onClick={() => {configure(true); choose('local')}}>{t('本地兼容服务')}</button>
        <button onClick={() => {localStorage.setItem('ai-mode', 'skip'); choose('skip')}}>{t('跳过')}</button>
      </div>
      : <>
      <div className="guide-row">
        <span>{t(mode==='local'?'本地兼容服务':'在线 API')} · {model || '—'}</span>
        <button aria-expanded={settings} onClick={()=>configure(!settings)}>{t('配置 AI')}</button>
      </div>
      <div hidden={!settings}>
      <button onClick={() => {personal.reset(); setReady(false); choose(''); show('')}}>{t('切换服务')}</button>
      <label>{t('模型名称')}<input value={model} placeholder="gpt-4o-mini" onChange={e => {select(e.target.value); show('')}} /></label>
      {mode === 'local'
        ? <label>{t('服务地址')}<input value={endpoint} onChange={e => {personal.reset(); address(e.target.value); allow(false)}} /></label>
        : <OnlineSettings token={token} model={model} ready={setReady} reset={()=>{
          personal.reset(); allow(false); show('')
        }}/> }
      <button disabled={!model.trim() || (mode==='online' && !ready)} onClick={() => send(true)}>{t('测试连接')}</button>
      <small>{t('测试仅发送 Reply OK')}</small>
      <div style={{whiteSpace:"pre-wrap"}}>{usage}</div>
      </div>
      {!settings && !configured && <p>{t(mode==='online'?'请先配置服务。Docker 重启后请重新配置在线密钥。':'请填写模型名称')}</p>}
    </>
  const messages = <>
      {!history.length && <p className={scoped?'cg-chat-intro':undefined}>
        {t('想从哪个概念开始？可以告诉我你的学习目标，或直接提问。')}
        {scoped&&<small>{t('也可以请向导分析资料、拓展知识，或规划建星与建域。候选成果由你审阅确认。')}</small>}
      </p>}
      {history.map(({question,answer,origin,proposalId,domainProposalId,domainMode,mapTarget,reviewEntry},index)=><article key={index}>
        <p className="guide-question">{question}</p>
        <small>{scoped?persona?.name??'认知向导':t('AI 向导')}</small>
        <p className="guide-answer">{answer}</p>
        {scoped&&domainProposalId&&onOpenDomain&&<div className="cg-reply-actions"><small>{domainMode==='planet'?'建星候选':domainMode==='domain'?'建域候选':'历史建星或建域提案'} · 查看当前实际状态</small><button type="button" data-testid="v2r-guide-open-domain" data-proposal-id={domainProposalId} onClick={()=>onOpenDomain({proposalId:domainProposalId,initialMode:domainMode})}>查看建星与建域提案</button></div>}
        {scoped&&proposalId&&onOpenProposal&&<div className="cg-reply-actions"><small>关系提案 · 查看当前实际状态</small><button type="button" data-testid="v2r-guide-open-proposal" data-proposal-id={proposalId} onClick={()=>onOpenProposal(proposalId)}>查看变更提案</button></div>}
        {scoped&&reviewEntry&&onOpenAssessment&&<div className="cg-reply-actions"><button type="button" onClick={()=>onOpenAssessment({reviewQueue:true})}>开始正式复习</button></div>}
        {scoped&&mapTarget&&onOpenKnowledgeMap&&<div className="cg-reply-actions"><small>下一步：核对候选图的目标与范围，确认后才开始生成。</small><button type="button" data-testid="v2r-guide-open-map-preview" onClick={()=>onOpenKnowledgeMap(mapTarget)}>查看并确认本次拓展</button></div>}
        {scoped&&<div className="cg-reply-actions">{origin&&<><small>实际模型回复 · 来源可追溯</small><button disabled={savedNotes.includes(index)} onClick={()=>{setCandidateTopic('');previewNote(index)}}>{savedNotes.includes(index)?'AI 笔记已保存':'保存为 AI 笔记（待整理）'}</button></>}<button disabled={savedSuggestions.includes(index)} onClick={()=>void saveSuggestion(index)}>{savedSuggestions.includes(index)?'建议已记录':'保存为建议'}</button></div>}
        {scoped&&origin&&notePreview===index&&<div className="cg-confirm"><p>将实际回复原文另存为独立 AI 笔记，保留来源，不建立正式知识或修改个人原文。</p><label>候选主题（可选）<input value={candidateTopic} maxLength={80} onChange={e=>setCandidateTopic(e.target.value)}/></label><small>填写仅作为待整理候选，不会自动归类或创建天体。</small><button onClick={()=>void saveAINote(index)}>确认保存 AI 笔记</button><button onClick={()=>previewNote(undefined)}>取消</button></div>}
      </article>)}
    </>
  const previews = enabled && <>
      {scoped&&plan&&<article aria-label="只读讨论方案"><h3>{plan.name} · 讨论候选</h3><p>{plan.discussion}</p><ol>{plan.branches.map(name=><li key={name}>{name}</li>)}</ol><p>普通对话的内容不是原生执行回执，不会创建天体。选择建星或建域 Skill 后才能生成实际批准提案。</p><button onClick={()=>draft('修改方案：')}>继续讨论</button><button onClick={()=>onOpenDomain?.({initialMode:'planet',initialTitle:plan.name})}>打开手工建星预览</button></article>}
      {!scoped&&plan && <Proposal key={generation} plan={plan} revise={() => {
        draft('修改方案：')
      }} commit={async added => {
        wait(true)
        try {
          await commit!(added)
          preview(undefined)
          show('已导入星系')
        } catch { show('导入失败，请重试') }
        finally { wait(false) }
      }}/>}
      {plan && <button onClick={()=>preview(undefined)}>取消预览</button>}
      {!scoped&&plan && <button onClick={() => {
        const next = [{name:plan.name, discussion:plan.discussion}, ...records]
        localStorage.setItem(recordKey, JSON.stringify(next))
        save(next)
        preview(undefined)
        show('已记录在本浏览器')
      }}>仅记录</button>}
      {scoped&&tree&&<article aria-label="只读知识结构"><h3>知识结构讨论候选</h3><p>{tree.path.join(' → ')}</p><ul>{tree.children.map((name,i)=><li key={i}>{name}</li>)}</ul><p>仅供阅读、讨论，不写入正式结构。</p><button onClick={()=>setTree(undefined)}>取消预览</button></article>}
      {!scoped&&tree && <StructurePreview key={generation} tree={tree} bodies={bodies} cancel={()=>setTree(undefined)} commit={async added=>{
        wait(true)
        try {
          await commit!(added)
          setTree(undefined)
          show('已补齐结构 · 待核验')
        } catch { show('导入失败，请重试') }
        finally { wait(false) }
      }}/>}
      {candidate && <>
        <Comparison route={candidate}/>
        <button onClick={async ()=>{
          wait(true)
          try {
            const response = await fetch(routeUrl, {
              method:'POST', headers:{'X-Workspace':encodeURIComponent(path || ''),'Content-Type':'application/json','X-Session':token},
              body:JSON.stringify(candidate)
            })
            if (!response.ok) throw Error()
            listRoutes(await response.json())
            suggest(undefined)
          } catch { show('航线保存失败，请重试') }
          finally { wait(false) }
        }}>确认航线</button>
        <button onClick={()=>suggest(undefined)}>拒绝类比</button>
      </>}
    </>
  const context = enabled && <details>
        <summary>{t('上下文')} · {item ? item.source || item.id : t('当前消息与偏好')}</summary>
        <small>{scoped?'仅发送当前消息和明确授权的原始片段。历史会话不会自动外发。':t('本地指代追问会附上前一问题，修订会附上当前方案与要求。勾选的记忆与授权资料随本次消息发送。')}</small>
        {!scoped&&personal.panel}
      {!scoped&&!!items.length && <label>{t('附加资料')}<select value={id} onChange={e => {pick(e.target.value); allow(false)}}>
        <option value="">{t('不附加')}</option>
        {items.map(i => <option key={i.id} value={i.id}>{i.region} · {i.source || i.id}</option>)}
      </select></label>}
      {item && (item.strict ? <p>{t('严格本地，禁止发送')}</p> : <>
        <p>{item.excerpt}</p>
        <label><input type="checkbox" checked={allowed} onChange={e => allow(e.target.checked)}/>
          本次授权将 {item.region} 中的上述片段发送到 {service}</label>
      </>)}
      </details>
  const extraTools = enabled && <details>
        <summary>{t('更多工具')}</summary>
      {!scoped&&path && !plan && !tree && !candidate && <button disabled={(scoped&&mode==='online'&&!paid)||(scoped&&!!activeSkill)||!model.trim() || !prompt.trim() || prompt.trim().length > 80 || (!!item && !allowed)}
        onClick={() => send(false,false,false,false,true)}>{t('发现类比')}</button>}
      {!scoped&&path && <Maintenance {...{path,token,mode,endpoint,model:scoped?model:personal.resolve("维护")}}/>}
      {scoped&&mode==='online'&&<p>后台维护暂不使用旧版全局在线配置；本次请使用明确授权的对话/只读候选。</p>}
      {scoped&&<p>跨章节、类比与后台分析统一从实际候选分析任务中显式发起，读取权限、预算和审批独立。</p>}
      {path && !plan && !tree && !goal && <button disabled={(scoped&&mode==='online'&&!paid)||(scoped&&!!activeSkill)||!model.trim() || !prompt.trim() || (!!item && !allowed)}
        onClick={() => send(false,false,false,true)}>{t('讨论长期目标')}</button>}
      {path && !plan && !tree && !goal && <button disabled={(scoped&&mode==='online'&&!paid)||(scoped&&!!activeSkill)||!model.trim() || !prompt.trim() || (!!item && !allowed)}
        onClick={() => send(false,false,true)}>{t('补齐结构')}</button>}
      {path && !plan && !tree && !goal && <button disabled={(scoped&&mode==='online'&&!paid)||(scoped&&!!activeSkill)||!model.trim() || !prompt.trim() || (!!item && !allowed)}
        onClick={() => send(false,true)}>{t('讨论星系')}</button>}
    {routes?.length === 0 && <p>{t('暂无类比航线')}</p>}
    {routes?.map(route => <section key={route.id}>
      <h3>类比航线 · {route.review?.passed?"已点亮":"待核验"}</h3>
      <Comparison route={route}/>
      {route.review && <p>{route.review.reason}</p>}
      {!route.review?.passed && <fieldset disabled={busy}>
        <legend>独立解释后提交至本地模型核验</legend>
        {(["mechanism","boundary"] as const).map(key=><label key={key}>
          {key==="mechanism"?"解释共同机制":"解释类比边界"}
          <textarea value={drafts[route.id+key]??""}
            onChange={e=>edit({...drafts,[route.id+key]:e.target.value})}/>
        </label>)}
        <button disabled={!!accessScope||!drafts[route.id+"mechanism"]?.trim() || !drafts[route.id+"boundary"]?.trim()} onClick={async ()=>{
          wait(true)
          failed("")
          try {
            const response = await fetch(routeUrl+"/"+route.id+"/verify",{
              method:"POST",headers:{"X-Workspace":encodeURIComponent(path||""),"Content-Type":"application/json","X-Session":token},
              body:JSON.stringify({endpoint,model:personal.resolve("航线核验"),mechanism:drafts[route.id+"mechanism"],boundary:drafts[route.id+"boundary"]})
            })
            if (!response.ok) throw Error()
            listRoutes(await response.json())
          } catch {failed(route.id)}
          finally {wait(false)}
        }}>核验航线</button>
        {accessScope&&<p>当前资料任务期间不调用未纳入预算的旧航线核验服务。</p>}
        {failure===route.id && <p role="alert">请检查本地模型配置后重试</p>}
      </fieldset>}
    </section>)}
    {!!records.length && <details><summary>星系讨论记录</summary>
      {records.map(({name,discussion},i) => <article key={i}><strong>{name}</strong><p>{discussion}</p></article>)}
    </details>}
      </details>
  const goals = !scoped&&enabled&&path&&<Goals bodies={bodies} locate={locate} token={token} path={path} onLocateKnowledge={onLocateKnowledge} draft={goal} interview={interview}/>
  const sendDisabled=!prompt.trim()||scoped&&(!durable.loaded||journal.busy)||(scoped&&externalMode!=='builtin'?!externalReady||prompt.length>4000:agentGrant?.approved.purpose==='task'?!grantTask:!localAction&&((directManaged&&!grantActive)||!configured||!!item&&!allowed||scoped&&mode==='online'&&!paid&&!grantChat||scoped&&!!activeSkill&&profile?.nativeTools!=='supported'))
  const compose = <div className="guide-compose">
      <textarea ref={composer} maxLength={32000} aria-label={t('消息')} placeholder={t('我想学人工智能，从注意力机制开始')} rows={scoped?2:3}
        value={prompt} disabled={scoped&&(journal.busy||!durable.loaded)} onChange={e => changePrompt(e.target.value)} onBlur={()=>{if(scoped)void durable.flush()}}
        onKeyDown={e=>{
          // Ordinary Enter still makes a line break, and IME confirmation may
          // not send the draft or bypass any service/authorization gate.
          if(!scoped||e.key!=='Enter'||!(e.ctrlKey||e.metaKey)||e.nativeEvent.isComposing||e.repeat)return
          e.preventDefault()
          if(!busy&&!sendDisabled)void send(false)
        }}/>
      <button type="button" aria-keyshortcuts={scoped?'Control+Enter Meta+Enter':undefined} disabled={sendDisabled} onClick={() => send(false)}>{t('发送')}</button>
    </div>
  const skillActions = <>
     {analysisSkill&&<div className="cg-service-actions"><button type="button" data-testid="v2r-guide-open-analysis" disabled={!canOpenAnalysis||!!materialGrant||personal.context.memories.length>0}
       onClick={()=>{if(accessScope&&activeSkill&&canOpenAnalysis)onOpenAnalysis?.({scopeId:accessScope.id,skillId:activeSkill.id,skillVersion:activeSkill.version,initialPrompt:prompt,initialMode:'chapters'})}}>打开候选分析与协作</button><small>先审阅具体分支、证据片段、模型和预算，不直接发送或提交。</small></div>}
     {planetSkill&&<div className="cg-service-actions">{activeSkill?.recommendedMode!=='domain'&&<button type="button" data-testid="v2r-guide-propose-planet" disabled={!canProposeDomain||!!materialGrant||personal.context.memories.length>0} onClick={()=>void send(false,false,false,false,false,false,'planet')}>生成普通建星提案</button>}
       {domainSkill&&<button type="button" data-testid="v2r-guide-propose-domain" disabled={!canProposeDomain||!!materialGrant||personal.context.memories.length>0} onClick={()=>void send(false,false,false,false,false,false,'domain')}>生成组合建域提案</button>}
       <small>普通建星仅确认星球及必要上层；组合建域可明确选择知识和获准关系。</small></div>}
     {relationSkill&&<div className="cg-service-actions"><button type="button" data-testid="v2r-guide-propose-changes" disabled={!canPropose||!!materialGrant||personal.context.memories.length>0} onClick={()=>void send(false,false,false,false,false,true)}>生成关系变更提案</button></div>}
    </>

  if(!scoped||!path)return <fieldset className="chat" disabled={busy}>
    {busy&&request.current&&<legend><button onClick={()=>request.current?.abort('cancel')}>取消发送</button></legend>}
    {legacySettings}
    <div role="log" aria-label={t('消息历史')} ref={log}>{messages}</div>
    <output role="status">{result}</output>
    {previews}{context}{extraTools}{goals}{compose}
  </fieldset>

  const draftError=/失败|冲突|另一处|保护尚未就绪/.test(durable.status)
  let sendHint=''
  if(!toolsOpen&&!result&&!busy){
    if(draftError)sendHint=durable.status
    else if(externalMode!=='builtin'&&prompt.trim())sendHint=externalReady?'当前消息将提交至已授权的外接 CLI。':'请在授权中心核对 CLI 连接与独立任务授权。'
    else if(materialGrant||journal.grant)sendHint='本次消息含已授权片段，可在「工具与设置」中撤销。'
    else if(prompt.trim()&&!localAction){
      if(!configured)sendHint='在「工具与设置」中配置 AI 服务。'
      else if(directManaged&&!grantActive)sendHint='向导尚未启用。打开 AI 服务设置即可。'
      else if(mode==='online'&&!paid&&!grantChat)sendHint='在「工具与设置」点一次「启用直接向导」即可。'
      else if(agentGrant?.approved.purpose==='task'&&!grantTask)sendHint='暂时不能发送；请查看 AI 服务状态和剩余用量。'
    }
  }
  useEffect(()=>{setAgentPlan(undefined);setAgentRoute(undefined)},[workspaceIdentity,path,journal.conversationId])
  async function approveAgentPlan(){if(!path||!agentPlan||agentPlan.context!==durable.capture().context||!agentPlan.value.canConfirm)return;wait(true);try{await confirmE1Plan({path,token},agentPlan.value,agentPlan.key);setAgentPlan(undefined);onPlanChanged?.();show('实际排程已明确确认。')}catch(e){show(e instanceof Error?e.message:'排程确认未完成。')}finally{wait(false)}}
  const activeBodies=activeWorkbenchBodies(bodies)
  const externalGalaxies=activeBodies.filter(body=>body.kind==='星系').map(({id,name})=>({id,name}))
  const externalPlanets=activeBodies.filter(body=>body.kind==='天体'&&body.celestial!=='卫星'&&externalGalaxies.some(g=>g.id===body.parent)).map(({id,name,parent})=>({id,name,galaxyId:parent}))
  return <div className="chat cg-chat" ref={chatHost} data-guide-pane={toolsOpen?'tools':'conversation'} onKeyDown={handleChatEscape}>
    <div className="cg-chat-toolbar">
      {externalMode!=='builtin'&&<span className="s10-task-mode" data-testid="v2r-s10-external-mode">{cliModeProvider(externalMode)==='codex'?'Codex CLI':'Claude Code CLI'}{isManualCliMode(externalMode)?' · 自己运行':''} · {externalReady?'授权内':'待就绪或授权'}</span>}

      <button type="button" ref={toolsToggle} disabled={busy} aria-expanded={toolsOpen} aria-controls={toolsId} onClick={()=>showTools(open=>!open)}>
        {t('工具与设置')} <span className="cg-chat-chevron" aria-hidden="true"/>
      </button>
    </div>
    <div role="log" className="cg-chat-pane cg-chat-thread" tabIndex={0} aria-label={t('消息历史')} ref={log} onScroll={rememberLogPosition} hidden={toolsOpen}>
      <fieldset className="cg-chat-content" disabled={busy}>
        {path&&scoped&&onOpenSuggestions&&<D2GuideSuggestionHint path={path} token={token} enabled={guideVisible&&!toolsOpen&&!busy&&guideContext!=='reading'} revision={journalRevision} onOpen={onOpenSuggestions}/>}
        {messages}{previews}</fieldset>
      {path&&agentRoute&&agentRoute.context===durable.capture().context&&<DirectRouteReview key={agentRoute.key} a={{path,token}} initial={agentRoute.draft} requestKey={agentRoute.key} onChanged={onPlanChanged} openRoute={onOpenLearningRoute} cancel={()=>setAgentRoute(undefined)}/>}
      {agentPlan&&agentPlan.context===durable.capture().context&&<PlanDiff before={agentPlan.value.before} p={agentPlan.value} busy={busy} onConfirm={()=>void approveAgentPlan()} onCancel={()=>setAgentPlan(undefined)}/>}
      {retry.current&&<button type="button" disabled={busy} onClick={()=>{retry.current=undefined;show('已放弃旧请求的重试身份；下一次发送为新调用，可能计费。')}}>开始新请求</button>}
    </div>
    <section ref={toolsPane} className="cg-chat-pane cg-chat-tools" id={toolsId} aria-label={t('工具与设置')} hidden={!toolsOpen}>
      <fieldset className="cg-chat-content" disabled={busy}>
        <div className="cg-chat-service">
          <div className="cg-guide-identity" data-guide-context={guideContext}>
            <small>{mode==='skip'?'仅离线 · 不调用模型':mode==='local'?'本地兼容服务':'在线 API'}{model?' · '+model:''}</small>
            <button type="button" ref={settingsToggle} aria-expanded={settings} onClick={()=>configure(!settings)}>配置 AI</button>
          </div>
          {profileError&&<p role="alert">{profileError}<button onClick={()=>retryProfile(n=>n+1)}>重试读取配置</button></p>}
          {!profile&&!profileError&&<p role="status">正在读取本工作区服务配置…</p>}
          {settings&&<ScopedGuideSettings path={path} token={token} saved={profile} onEnable={enableDirect} directFee={directFee} setDirectFee={setDirectFee} onSaved={value=>{applyProfile(value);personal.reset();show('')}}/>}
          {mode==='skip'&&<small>离线可检索与整理；配置真实模型服务后即可对话。</small>}
          {agentGrant?.receipt.direct&&agentGrant.receipt.state==='active'&&<button type="button" onClick={async()=>{try{const latest=await queryAgentGrant({path,token},agentGrant);await revokeAgentGrant({path,token},latest);directEpoch.current++;setAgentGrant(undefined);setAccessScope(undefined);setProfile(prev=>prev?{...prev,directManaged:true,directEnabled:false}:prev);setDirectId(undefined);setTaskMode(false);show('向导已关闭；不会再发起请求。')}catch(e){show(e instanceof Error?e.message:'关闭失败，请重试。')}}}>关闭直接向导</button>}
        </div>
        <details className="cg-authorization-center" data-testid="g4-authorization-center" open={grantToolsOpen} onToggle={e=>setGrantToolsOpen(e.currentTarget.open)}>
        <summary ref={authorizationSummary}>高级工具</summary>
        <details ref={cliControls} open={externalMode!=='builtin'?true:undefined}><summary>连接自己的 Codex / Claude CLI</summary><p>自己运行：选择已登录的本机 CLI 和模型，按步骤复制临时连接命令和任务指令。只有工具实际连接后才算接通，安装或登录本身不代表连接成功。</p>
        <S10ExternalAgentPanel ref={externalAgent} path={path} token={token} workspaceIdentity={workspaceIdentity}
          visible={guideVisible&&toolsOpen} mode={externalMode} onModeChange={value=>{setExternalMode(value);setExternalReady(false);show('')}}
          galaxyOptions={externalGalaxies} planetOptions={externalPlanets} onReadyChange={setExternalReady}
          onOpenDomain={target=>onOpenDomain?.(target)} onOpenKnowledgeMap={target=>onOpenKnowledgeMap?.(target)}/></details>
        <details><summary>指定私有资料或管理以前的任务</summary>
        <nav className="cg-authorization-navigation" aria-label="授权中心导航">
          <button type="button" onClick={openTaskScope}>资料与范围</button>
          <button type="button" onClick={()=>focusTool(toolsPane.current,authorizationBudget.current)}>会话预算与时限</button>
          <button type="button" onClick={()=>focusTool(toolsPane.current,authorizationList.current)}>到期与撤销</button>
          <button type="button" onClick={openCliControls}>连接 CLI</button>
        </nav>
        <p>当前服务：{externalMode==='builtin'?(profile?.configured?profile.model:'尚未配置内置模型'):(cliModeProvider(externalMode)==='codex'?'Codex CLI':'Claude Code CLI')}。同一范围和预算内可重复使用；批准调用不等于批准建星、收录知识或记入成绩。</p>
        {grantToolsOpen&&<div ref={authorizationList} className="cg-authorization-target" tabIndex={-1} role="group" aria-label="授权到期与撤销"><G4GrantSummary key={workspaceIdentity??path} path={path} token={token} revision={(agentGrant?.receipt.version??0)*100000+assessmentGrantRevision} galaxyNames={Object.fromEntries(externalGalaxies.map(g=>[g.id,g.name]))} onRevoked={(kind,id)=>{if(kind==='scope'&&accessScope?.id===id){setMaterialGrant(undefined);setAccessScope(undefined)}if(agentGrant&&(agentGrant.receipt.id===id||agentGrant.approved.scopeId===id))void refreshAgentBudget(agentGrant)}}/></div>}
        <G5AssessmentSession galaxyLabelPrefix="评估范围 · " key={workspaceIdentity??path} path={path} token={token} profile={profile} scope={accessScope} galaxies={externalGalaxies} onCreated={()=>bumpAssessmentGrantRevision(n=>n+1)}/>
        <div ref={scopeControls}><GuideAccess path={path} token={token} bodies={bodies} profile={profile} purpose={prompt} usage={usage}
          scope={accessScope} grant={materialGrant} onScope={setAccessScope} onGrant={setMaterialGrant}
          refreshRevision={accessRevision} enabled={configured} openRequest={scopeOpenRequest}/></div>
        <div ref={authorizationBudget} className="cg-authorization-target" tabIndex={-1} role="group" aria-label="会话预算与时限"><S10GrantControls path={path} token={token} profile={profile} sharedFee={directFee} onFee={setDirectFee} scope={accessScope} conversationId={journal.conversationId} grant={agentGrant} onGrant={changeGrant} taskMode={taskMode} onTaskModeChange={setTaskMode}/></div>
        </details></details>
        <details><summary>查看知识与已有任务</summary><V2RSkillRecommendation path={path} token={token} prompt={prompt} scope={accessScope}
          activeSkill={activeSkill?{id:activeSkill.id,mode:activeSkill.recommendedMode}:undefined}
          onLoad={(skill,mode)=>invokeSkill('@Skill '+skill.id,skill,mode)} onOpenScope={openTaskScope}/>
        {(onOpenKnowledgeMap||onOpenAnalysisHub||onOpenDomain||onOpenApprovalHub)&&<nav className="cg-workflow-hub" aria-label="知识工作流">
          <h3>知识工作流</h3>
          <p>在对话中说明要学习的领域，向导会按需引导；也可查看或恢复已有工作。打开入口不执行任务或批准变更。</p>
          {onOpenKnowledgeMap&&<button type="button" data-testid="v2r-guide-knowledge-map" onClick={()=>onOpenKnowledgeMap(accessScope&&!accessScope.parentId&&!materialGrant&&!journal.grant?{scopeId:accessScope.id}:undefined)}>AI 知识拓展图 <span aria-hidden="true">↗</span></button>}
          {onOpenAnalysisHub&&<button type="button" data-testid="v2r-guide-analysis-hub" onClick={onOpenAnalysisHub}>候选分析与协作 <span aria-hidden="true">↗</span></button>}
          {onOpenDomain&&<button type="button" data-testid="v2r-guide-domain-hub" onClick={()=>onOpenDomain({})}>建星与建域 <span aria-hidden="true">↗</span></button>}
          {onOpenAssessment&&<button type="button" onClick={()=>onOpenAssessment({reviewQueue:true})}>今日复习 <span aria-hidden="true">↗</span></button>}
          {onOpenApprovalHub&&<button type="button" data-testid="v2r-guide-approval-hub" onClick={onOpenApprovalHub}>关系与变更审批 <span aria-hidden="true">↗</span></button>}
        </nav>}
        <details className="cg-skill-panel"><summary>Skill 工作流</summary><V2RSkillEditor path={path} token={token} onInvoke={invokeSkill}/></details>

        {activeSkill&&<p data-testid="v2r-loaded-skill">已选择 Skill · {activeSkill.selector} · 版本 {activeSkill.version} {profile?.nativeTools!=='supported'?'（需要通过原生工具调用测试）':''}<button onClick={cancelSkill}>取消 Skill</button></p>}
        {activeSkill?.recommendedMode==='study'&&<p data-testid="v2r-guide-study-boundary">当前 Skill 不直接改动排程或掌握度；成果目标与实际计划可以在下方约定，变更需要实际预览。 <button type="button" onClick={()=>showGoalTools(true)}>打开成果目标</button></p>}
        {activeSkill&&<small>{relationSkill?'普通发送仍仅检查范围。生成关系提案需要先在「资料、权限与预算」中授权当前父任务，再使用独立按钮；不会自动提交。':'当前 Skill 只读预览；Skill 本身不授予资料权限，不创建或修改任何知识。'}</small>}
        {skillActions}{context}</details>
        {journal.panel}
        {onOpenJournal&&<nav className="cg-service-actions" aria-label="向导统一管理">
          <button data-testid="v2r-c6-open-tasks" type="button" onClick={()=>onOpenJournal('tasks',accessScope?.id)}>统一任务记录</button>
          <button data-testid="v2r-c6-open-memory" type="button" onClick={()=>onOpenJournal('memory',accessScope?.id)}>记忆与历史</button>
          <button data-testid="v2r-c6-open-persona" type="button" onClick={()=>onOpenJournal('settings')}>向导设置</button>
        </nav>}
        {onOpenSuggestions&&<button type="button" onClick={()=>onOpenSuggestions({tab:"suggestions"})}>查看建议</button>}
        {extraTools}
        <details open={!!goal||goalToolsOpen} onToggle={e=>showGoalTools(e.currentTarget.open)}><summary>长期成果目标</summary>{(goal||goalToolsOpen)&&<E1GoalPanel path={path} token={token} initialGoal={goal} onInterviewClosed={()=>interview(undefined)} onChanged={onPlanChanged} onOpenLearningRoute={onOpenLearningRoute} onOpenAssessment={onOpenAssessment} refreshRevision={journalRevision}/>}</details>
        <div className="cg-draft-status">
          <small role="status">{durable.status}</small>
          {draftError&&<button onClick={durable.retry}>重试保存草稿</button>}
          {durable.hasLegacy&&<button type="button" disabled={!!prompt||journal.busy} onClick={()=>void durable.restoreLegacy()}>恢复独立旧版正常草稿</button>}
        </div>
        {guideVisible&&toolsOpen&&<C6GuideVisual form={guideForm==='solid'&&!allowGuide3D?'icon':guideForm}
          name={persona?.name} allow3D={allowGuide3D} onFormChange={onGuideFormChange} onOpen3D={onOpenGuide3D}/>}
      </fieldset>
    </section>
    <div className="cg-chat-footer">
      <div className="cg-chat-status">
        {!toolsOpen&&!busy&&prompt.trim()&&((directManaged&&!grantActive)||(mode==='online'&&!paid&&!grantChat&&!grantTask)||externalMode!=='builtin'&&!externalReady||agentGrant?.approved.purpose==='task'&&!grantTask)&&<button type="button" onClick={()=>{showTools(true);configure(true)}}>配置 AI 服务</button>}<output role="status">{result||sendHint||''}</output>
        {busy&&request.current&&<button type="button" onClick={()=>request.current?.abort('cancel')}>取消发送</button>}
        {externalMode==='builtin'&&busy&&agentGrant?.receipt.state==='active'&&<button type="button" onClick={()=>void revokeInFlight()}>撤销授权并停止</button>}
      </div>
      <fieldset className="cg-chat-content" disabled={busy}>{compose}</fieldset>
    </div>
  </div>
}
