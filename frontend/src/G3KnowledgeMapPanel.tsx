import {useEffect,useRef,useState} from 'react'
import type {Body} from './BodyEditor'
import {changeC5,createC5Scope,readC5Scope,readC5Profile,readC5Skills,startC5,readC5,type C5Scope,type C5Task,type C5Access} from './C5Client'
import {changeC6Task,readC6Task} from './C6MemoryClient'
import type {GuideSettings} from './GuideClient'
import type {SkillRegistry} from './V2RSkillEditor'
import {readDirectMaps,expandDirectMap,importDirectMap,readG3GraphBatch,readKnowledgeMaps,previewKnowledgeExpansion,validateKnowledgeExpansionPreview,mergeKnowledgeExpansion,grantKnowledgeImport,previewKnowledgeImport,type KnowledgeMapGraph,type G3KnowledgeMapTarget,type G3ExpansionInput,type G3ExpansionPreview} from './G3KnowledgeMapClient'
import {G3KnowledgeMapView} from './G3KnowledgeMapView'
import './g3-knowledge-map-panel.css'

export type G3KnowledgeMapPanelProps={path:string;token:string;workspaceIdentity:string;bodies:Body[];visible?:boolean;target?:G3KnowledgeMapTarget;refreshRevision?:number;onScopeChanged?:(scopeId?:string)=>void;onGraphsChanged?:()=>void;onGraphs?:(data:{scope:C5Scope;graphs:KnowledgeMapGraph[]})=>void;onOpenDomain:(proposalId:string)=>void;onOpenGraph?:(graphId:string)=>void;onOpenAISettings?:()=>void;onDismiss?:()=>void}
type Run={input:G3ExpansionInput;graphId:string;galaxyIds:string[];scopeId:string;authorizedGrantId?:string}
type Preview={value:G3ExpansionPreview;input:G3ExpansionInput;resume?:string;authorizedGrantId?:string}
const int=(value:number,low:number,high:number)=>Number.isInteger(value)&&value>=low&&value<=high
const key=(values:string[])=>JSON.stringify([...values].sort())
const errorText=(e:unknown)=>e instanceof Error?e.message:'当前真实请求未完成，请重试。'
const titles:Record<C5Task['status'],string>={running:'正在拓展',ready:'生成完成，尚未保存候选图',partial:'部分失败，不能保存不完整拓展',failed:'拓展失败',paused:'已暂停',cancelled:'已取消',invalidated:'任务已失效'}
const safePlanet=(body:Body,bodies:Body[])=>body.kind==='天体'&&body.celestial!=='卫星'&&!body.archived&&bodies.some(x=>x.id===body.parent&&x.kind==='星系'&&!x.archived)

function GraphBatchNotice({metadata,tokenBudget}:{metadata:unknown;tokenBudget?:number}){
 const batch=readG3GraphBatch(metadata)
 if(!batch||tokenBudget!==undefined&&batch.outputCap>tokenBudget)return null
 return <p data-testid="v2r-g3-map-graph-batch">本批有限探索，并非完整知识图。最多 {batch.maxNodes} 个节点 / {batch.maxEdges} 条关系；后续可选择继续，每批仍须明确确认，不会自动开启下一批付费调用。</p>
}

export function G3KnowledgeMapPanel(props:G3KnowledgeMapPanelProps){return <Session key={JSON.stringify([props.workspaceIdentity,props.path])} {...props}/>}
function Session({path,token,bodies,visible=true,target,refreshRevision=0,onScopeChanged,onGraphsChanged,onGraphs,onOpenDomain,onOpenGraph,onOpenAISettings}:G3KnowledgeMapPanelProps){
 const ctx={path,token},[profile,setProfile]=useState<GuideSettings>(),[skills,setSkills]=useState<SkillRegistry>(),[skill,setSkill]=useState('builtin:analysis')
 const [scope,setScope]=useState<C5Scope>(),[graphs,setGraphs]=useState<KnowledgeMapGraph[]>([]),[freshScope,setFreshScope]=useState<{id:string;revision:number}>(),[scopeInput,setScopeInput]=useState(''),[galaxies,setGalaxies]=useState<string[]>([])
 const [scopeCalls,setScopeCalls]=useState(8),[scopeChars,setScopeChars]=useState(200000),[scopeMode,setScopeMode]=useState<'create'|'existing'>('create')
 const [goal,setGoal]=useState(''),[graphId,setGraphId]=useState(''),[focus,setFocus]=useState<string[]>([]),[selected,setSelected]=useState<string[]>([]),[planet,setPlanet]=useState('')
 const [chars,setChars]=useState(50000),[output,setOutput]=useState(8000),[timeout,setTimeoutSeconds]=useState(45),[fee,setFee]=useState(''),[allowPaid,setAllowPaid]=useState(false)
 const [preview,setPreview]=useState<Preview>(),[task,setTask]=useState<C5Task>(),[run,setRun]=useState<Run>(),[busy,setBusy]=useState(''),[error,setError]=useState(''),[notice,setNotice]=useState('')
 const [reload,bumpReload]=useState(0),[pendingTarget,setPendingTarget]=useState<G3KnowledgeMapTarget>(),[pendingPrepared,setPendingPrepared]=useState<G3KnowledgeMapTarget>(),seenTarget=useRef(''),request=useRef<AbortController|undefined>(undefined),poll=useRef<AbortController|undefined>(undefined)
 const profileReady=!!profile?.configured&&profile.nativeTools==='supported'&&profile.mode!=='skip'
 const supportsAnalysis=(s:SkillRegistry['skills'][number])=>{const declared=(s as typeof s&{capabilities?:string[]}).capabilities;return Array.isArray(declared)?declared.includes('analyze_candidates'):s.id==='builtin:analysis'}
 const analysisSkills=skills?.skills.filter(supportsAnalysis)??[],chosenSkill=analysisSkills.find(s=>s.id===skill)
 const scopeFresh=visible&&!!scope&&freshScope?.id===scope.id&&freshScope.revision===refreshRevision
 const graph=scopeFresh?graphs.find(g=>g.id===graphId):undefined,pendingTask=!!task&&['running','paused','ready'].includes(task.status),frozen=!!busy||!!preview||pendingTask||!scopeFresh
 const allGalaxies=bodies.filter(b=>b.kind==='星系'&&!b.archived),planets=bodies.filter(b=>safePlanet(b,bodies)&&scope?.galaxyIds.includes(b.parent))
 useEffect(()=>{if(!visible)return;const c=new AbortController();void readC5Profile({...ctx,signal:c.signal}).then(async p=>{if(c.signal.aborted)return;setProfile(p);if(p.directManaged!==undefined)return;const s=await readC5Skills({...ctx,signal:c.signal});if(c.signal.aborted)return;setSkills(s);setSkill(old=>s.skills.some(x=>x.id===old&&supportsAnalysis(x))?old:s.skills.find(supportsAnalysis)?.id??'')}).catch(e=>{if(!c.signal.aborted)setError(errorText(e))});return()=>c.abort()},[path,token,visible,reload])
 useEffect(()=>()=>{request.current?.abort();poll.current?.abort()},[])
 useEffect(()=>{
  if(!visible||profile?.directManaged!==undefined){setFreshScope(undefined);return}
  if(!scope||scopeFresh||busy||request.current)return
  const c=new AbortController(),id=scope.id
  // Re-entering after approval/settings or a policy update is read-only. Do
  // not render the old graph while current owner and policy are re-checked.
  void (async()=>{
   try{
    const current=await readC5Scope({...ctx,signal:c.signal},id)
    if(current.id!==id||current.parentId||current.cancelled||current.active===false)throw Error('原父范围不再有效。')
    const rows=await readKnowledgeMaps(path,token,id,c.signal)
    if(rows.some(g=>key(g.galaxyIds)!==key(current.galaxyIds)))throw Error('实际图与当前范围不匹配。')
    if(c.signal.aborted)return
    setScope(current);setGraphs(rows);setFreshScope({id,revision:refreshRevision})
    const prior=graphs.find(g=>g.id===graphId),next=rows.find(g=>g.id===graphId)
    if(graphId&&(prior?.version!==next?.version||!next)){setFocus([]);setSelected([]);setPreview(undefined);setAllowPaid(false);if(!next)setGraphId('')}
   }catch(e){if(!c.signal.aborted){setScope(undefined);setGraphs([]);setFreshScope(undefined);setGraphId('');setFocus([]);setSelected([]);setPreview(undefined);setAllowPaid(false);onScopeChanged?.(undefined);setScopeMode('existing');setError('原范围未通过当前权限校验，已隐藏其图与选点：'+errorText(e))}}
  })();return()=>c.abort()
 },[path,token,visible,scope?.id,scopeFresh,busy,refreshRevision])
 useEffect(()=>{
  if(!visible||!target)return
  const stamp=JSON.stringify(target);if(stamp===seenTarget.current)return;seenTarget.current=stamp
  if(pendingTask||preview){setError('先处理现有拓展任务或取消未发送预览；未覆盖其目标。');return}
  if(target.preparedExpansion&&target.expansionInput&&target.scopeId&&target.grantId){
   setPendingPrepared(target);setNotice('已取得实际工具预览，正在核对原授权父范围；不会重复生成预览。')
   if(scope?.id!==target.scopeId||!scopeFresh){setScopeInput(target.scopeId);setScopeMode('existing');void perform('正在核对工具已授权的父范围',async a=>useScope(a,await readC5Scope(a,target.scopeId!)))}
   return
  }
  if(target.scopeId&&target.scopeId!==scope?.id){setScopeInput(target.scopeId);setScopeMode('existing')}
  if(target.graphId)setPendingTarget(target)
  else if(target.goal!==undefined){setGraphId('');setFocus([]);setSelected([]);setGoal(target.goal)}
 },[visible,JSON.stringify(target)])
 useEffect(()=>{
  if(!pendingPrepared||!scope||!scopeFresh||busy||pendingPrepared.scopeId!==scope.id)return
  const {preparedExpansion,expansionInput,grantId}=pendingPrepared
  try{
   if(!preparedExpansion||!expansionInput||!grantId||preparedExpansion.expiresAt*1000<=Date.now())throw Error('实际工具预览已过期，请回向导重新请求。')
   validateKnowledgeExpansionPreview(preparedExpansion,expansionInput)
   const actual=graphs.find(g=>g.id===preparedExpansion.graphId)
   if(expansionInput.version>0&&(!actual||actual.version!==expansionInput.version||!expansionInput.focus.every(id=>actual.nodes.some(n=>n.id===id)))||expansionInput.version===0&&!!actual)throw Error('工具选择的图版本或焦点已变化，未发送后续模型请求。')
   setGraphId(actual?.id??'');setGoal(expansionInput.goal);setFocus([...expansionInput.focus]);setSelected([]);setChars(expansionInput.maxInputChars);setOutput(expansionInput.maxOutputTokens);setTimeoutSeconds(expansionInput.timeoutSeconds);setFee(expansionInput.maxFeeCents==null?'':String(expansionInput.maxFeeCents));setSkill(expansionInput.skillId);setAllowPaid(false)
   setPreview({value:preparedExpansion,input:expansionInput,authorizedGrantId:grantId});setNotice('真实工具预览已绑定原任务授权；确认后继续实际拓展，不重复请求工具预览。')
  }catch(e){setError(errorText(e))}finally{setPendingPrepared(undefined)}
 },[pendingPrepared,scope,scopeFresh,graphs,busy])
 useEffect(()=>{
  if(!pendingTarget||!scope||!scopeFresh||pendingTarget.scopeId&&scope.id!==pendingTarget.scopeId)return
  const real=graphs.find(g=>g.id===pendingTarget.graphId)
  if(!real){setError('当前范围没有该实际拓展图；请核验原父范围。');return}
  if(pendingTarget.version!==undefined&&pendingTarget.version!==real.version){setError('拓展图版本已变化；请重新选择当前图中的节点。');setPendingTarget(undefined);return}
  const ids=new Set(real.nodes.map(n=>n.id)),f=pendingTarget.focus??[],s=pendingTarget.selected??[]
  if(f.length>10||s.length>100||new Set(f).size!==f.length||new Set(s).size!==s.length||![...f,...s].every(id=>ids.has(id))){setError('选点身份或数量无效；请重新选择。');setPendingTarget(undefined);return}
  setGraphId(real.id);setGoal(real.goal);setFocus(f);setSelected(s);setPendingTarget(undefined)
 },[pendingTarget,scope,scopeFresh,graphs])
 useEffect(()=>{
  if(!visible||!scopeFresh||busy||task?.status!=='running')return
  const c=new AbortController();poll.current=c;let timer:number|undefined
  const check=async()=>{try{const next=await readC5({...ctx,signal:c.signal},task.id);if(c.signal.aborted)return;setTask(old=>old?.id===next.id&&old.version<=next.version?next:old);if(next.status==='running')timer=window.setTimeout(check,650)}catch(e){if(!c.signal.aborted)setError('未能读取任务状态（不自动重试模型调用）：'+errorText(e))}}
  timer=window.setTimeout(check,350);return()=>{c.abort();window.clearTimeout(timer)}
 },[visible,scopeFresh,busy,task?.id,task?.status,task?.version,path,token])
 async function perform(label:string,work:(a:C5Access)=>Promise<void>){
  if(request.current)return
  poll.current?.abort();const c=new AbortController();request.current=c;setBusy(label);setError('');setNotice('')
  try{await work({...ctx,signal:c.signal})}catch(e){if(!c.signal.aborted)setError(errorText(e))}finally{if(request.current===c)request.current=undefined;if(!c.signal.aborted)setBusy('')}
 }
 function publish(current:C5Scope,rows:KnowledgeMapGraph[]){
  setScope(current);setGraphs(rows);setFreshScope({id:current.id,revision:refreshRevision});setScopeInput(current.id);setGalaxies(current.galaxyIds)
  onScopeChanged?.(current.id);onGraphs?.({scope:current,graphs:rows});onGraphsChanged?.()
 }
 async function useScope(a:C5Access,value:C5Scope){
  if(!value.id||value.parentId||value.cancelled||value.active===false||!Array.isArray(value.galaxyIds))throw Error('请使用当前有效的父任务，不使用子任务或失效授权。')
  const rows=await readKnowledgeMaps(path,token,value.id,a.signal)
  if(rows.some(g=>key(g.galaxyIds)!==key(value.galaxyIds)))throw Error('返回图与当前范围不匹配。')
  if(a.signal?.aborted)return
  publish(value,rows);setChars(c=>Math.min(c,value.remainingInputChars));setAllowPaid(false)
  if(!rows.some(g=>g.id===graphId)){setGraphId('');setFocus([]);setSelected([])}
  if(!value.galaxyIds.includes(bodies.find(b=>b.id===planet)?.parent??''))setPlanet('')
 }
 function establishScope(){
  if(!profileReady||scopeMode==='create'&&(!int(scopeCalls,2,50)||!int(scopeChars,1,500000))||scopeMode==='existing'&&!scopeInput.trim())return
  void perform('正在核验限定父任务',async a=>{
   const value=scopeMode==='existing'?await readC5Scope(a,scopeInput.trim()):await createC5Scope(a,{label:(goal.trim()||'AI知识拓展图').slice(0,120),galaxyIds:galaxies,noteIds:[],maxCalls:scopeCalls,maxInputChars:scopeChars})
   await useScope(a,value)
  })
 }
 function refresh(){if(scope)void perform('正在读取实际拓展图',async a=>useScope(a,await readC5Scope(a,scope.id)))}
 function pickGraph(id:string){if(frozen)return;setGraphId(id);setFocus([]);setSelected([]);setAllowPaid(false);setError('');const real=graphs.find(g=>g.id===id);if(real)setGoal(real.goal);else setGoal('')}
 function toggle(id:string,which:'focus'|'import'){
  if(busy||preview||pendingTask||!graph?.nodes.some(n=>n.id===id))return
  const old=which==='focus'?focus:selected,limit=which==='focus'?10:100,update=which==='focus'?setFocus:setSelected
  if(old.includes(id))update(old.filter(x=>x!==id));else if(old.length<limit)update([...old,id]);else setError(`一次最多选择 ${limit} 个节点。`)
  if(which==='focus')setAllowPaid(false)
 }
 const budgetValid=!!scope&&scope.remainingCalls>=2&&int(chars,1,Math.min(500000,scope.remainingInputChars))&&int(output,64,50000)&&int(timeout,1,60)&&(!fee||int(+fee,0,100000000))&&(profile?.mode!=='online'||allowPaid)
 const canGenerate=profileReady&&!!chosenSkill&&budgetValid&&goal.trim().length>=1&&goal.trim().length<=500&&(!graph||focus.length>0&&focus.length<=10)
 function prepare(resuming=false){
  if(!scope||!scopeFresh||!chosenSkill||!profileReady||!budgetValid)return
  if(resuming&&run?.authorizedGrantId)return setError('此任务受原会话授权绑定。请回向导重新取得同一任务的有效授权与实际预览；不退回未纳入授权的旧调用路径。')
  if(resuming&&(!run||task?.status!=='paused'||scope.id===run.scopeId||key(scope.galaxyIds)!==key(run.galaxyIds)))return setError('恢复需要重新建立相同星系集合的有效父范围；目标、版本与焦点保持原样。')
  if(!resuming&&(!canGenerate||pendingTask))return
  const input:G3ExpansionInput={scopeId:scope.id,goal:resuming?run!.input.goal:goal.trim(),version:resuming?run!.input.version:graph?.version??0,focus:resuming?[...run!.input.focus]:[...focus],maxInputChars:chars,maxOutputTokens:output,timeoutSeconds:timeout,allowPaid:profile?.mode==='online'&&allowPaid,...(fee?{maxFeeCents:+fee}:{}),skillId:resuming?run!.input.skillId:chosenSkill.id,skillVersion:resuming?run!.input.skillVersion:chosenSkill.version}
  void perform('正在生成真实外发预览',async a=>{const value=await previewKnowledgeExpansion(a,input);if(a.signal?.aborted)return;if((resuming?run?.graphId:graph?.id)&&value.graphId!==(resuming?run?.graphId:graph?.id))throw Error('返回目标图身份不同；未发送模型请求。');setPreview({value,input,...(resuming?{resume:task!.id}:{})})})
 }
 function start(){
  if(!preview||!scope||!scopeFresh||preview.input.scopeId!==scope.id)return
  if(preview.value.expiresAt*1000<=Date.now()){setPreview(undefined);setAllowPaid(false);return setError('外发预览已过期，请重新预览。')}
  const current=preview;setAllowPaid(false)
  void perform(current.resume?'正在恢复同一任务':'正在启动明确授权的任务',async a=>{
   let value:C5Task
   if(current.resume){const journal=await readC6Task(a,'analysis',current.resume);await changeC6Task(a,journal,'resume',current.value.previewToken);value=await readC5(a,current.resume)}
   else value=await startC5(a,current.value)
   if(a.signal?.aborted)return
   if(value.scopeId!==scope.id||value.mode!=='planning'||value.skillId!==current.input.skillId||value.skillVersion!==current.input.skillVersion||current.resume&&value.id!==current.resume)throw Error('任务启动回执与当前范围或 Skill 不同，未保存候选。')
   setRun({input:current.input,graphId:current.value.graphId,galaxyIds:[...scope.galaxyIds],scopeId:scope.id,authorizedGrantId:current.authorizedGrantId});setTask(value);setPreview(undefined)
  })
 }
 function taskAction(action:'pause'|'cancel'){
  if(!task)return;const id=task.id
  void perform(action==='pause'?'正在暂停实际拓展':'正在取消实际拓展',async a=>{const journal=await readC6Task(a,'analysis',id);await changeC6Task(a,journal,action);const value=await readC5(a,id);if(!a.signal?.aborted){setTask(value);setAllowPaid(false)}})
 }
 function readTask(){if(task)void perform('正在读取实际任务状态',async a=>{const value=await readC5(a,task.id);if(!a.signal?.aborted)setTask(value)})}
 function saveGraph(){if(!task||task.status!=='ready'||!run||!scope||task.scopeId!==scope.id)return;void perform('正在保存候选拓展图',async a=>{
  const saved=await mergeKnowledgeExpansion(a,task,run.graphId),nextScope=await readC5Scope(a,scope.id),rows=await readKnowledgeMaps(path,token,scope.id,a.signal)
  if(a.signal?.aborted)return
  if(!rows.some(g=>g.id===saved.id&&g.version>=saved.version))throw Error('已收到保存回执，但当前图目录尚未同步；请重新读取。')
  publish(nextScope,rows);setGraphId(saved.id);setGoal(saved.goal);setFocus([]);setSelected([]);setTask(undefined);setRun(undefined);setAllowPaid(false);setNotice(`已保存真实候选图 v${saved.version}；没有写入个人知识、成绩或航道。`)
 })}
 function importGrant(allowed:boolean){if(!scope)return;void perform('正在核对独立收录权限',async a=>{await grantKnowledgeImport(a,scope.id,allowed);const current=await readC5Scope(a,scope.id);if(!a.signal?.aborted){setScope(current);setNotice(allowed?'已允许本父任务生成收录预览；仍需逐项审批。':'已撤回本父任务的收录权限。')}})}
 function importing(){if(!scope||!graph||!selected.length||!planets.some(p=>p.id===planet)||!scope.changeActions?.includes('domain')||frozen)return;void perform('正在生成选点收录的真实 C4 预览',async a=>{const plan=await previewKnowledgeImport(a,{scopeId:scope.id,graphId:graph.id,version:graph.version,selected:[...selected],planetId:planet});if(!a.signal?.aborted)onOpenDomain(plan.proposalId)})}
 const scopeEditable=!busy&&!preview&&(!pendingTask||task?.status==='paused')
 if(!profile)return <section className="g3-map-panel"><p role="status">正在读取知识图服务…</p>{error&&<p role="alert">{error}</p>}</section>
 if(profile.directManaged!==undefined)return <DirectMapPanel key={path} path={path} token={token} bodies={bodies} visible={visible} target={target} profile={profile} refreshRevision={refreshRevision} onGraphsChanged={onGraphsChanged} onOpenDomain={onOpenDomain} onOpenAISettings={onOpenAISettings} onOpenGraph={onOpenGraph}/>
 return <section className="g3-map-panel" data-testid="v2r-g3-map-panel" aria-label="AI 知识拓展图">
  <header><h3>AI 知识拓展图</h3><p>探索未想到的知识、先修条件和跨域类比。这里的图只记录模型候选；明确选点收录后才会在个人宇宙生成待建地块。</p></header>
  {!profileReady&&<p className="g3-map-status">{profile?'当前模型未配置、处于离线模式，或未通过原生工具调用检查。':'正在读取实际服务配置…'} {onOpenAISettings&&<button type="button" onClick={onOpenAISettings}>配置 AI</button>} <button type="button" disabled={!!busy} onClick={()=>bumpReload(n=>n+1)}>重新读取配置</button></p>}
  {error&&<p role="alert" className="g3-map-error">{error}</p>}{notice&&<p role="status" className="g3-map-status">{notice}</p>}{busy&&<p role="status">{busy}…</p>}
  <section className="g3-map-card"><h4>1 · 本次资料范围</h4>
   {scope&&!scopeFresh&&<p role="status">正在重新核验原父范围与候选图…</p>}
   {scope&&scopeFresh&&<p data-g3-map-scope={scope.id}><strong>{scope.label}</strong> · {scope.galaxyIds.length} 个星系 · 剩余 {scope.remainingCalls} 次 / {scope.remainingInputChars} 字符 <button type="button" disabled={!!busy||pendingTask||!!preview} onClick={refresh}>刷新图目录</button></p>}
   <details open={!scope||task?.status==='paused'?true:undefined}><summary>{scope?'核验或更换父任务范围':'明确选择父任务范围'}</summary>
    <fieldset disabled={!scopeEditable}><label>范围方式<select value={scopeMode} onChange={e=>setScopeMode(e.target.value as typeof scopeMode)}><option value="create">建立限定星系范围（不附原始笔记）</option><option value="existing">核验已有父任务</option></select></label>
    {scopeMode==='existing'?<label>已有父任务 ID<input value={scopeInput} onChange={e=>setScopeInput(e.target.value)}/></label>:<><fieldset><legend>知识拓展适用星系（不选择时只探索主题）</legend>{allGalaxies.map(g=><label key={g.id} className="g3-map-check"><input type="checkbox" checked={galaxies.includes(g.id)} onChange={e=>setGalaxies(old=>e.target.checked?[...old,g.id]:old.filter(id=>id!==g.id))}/>{g.name}</label>)}</fieldset><div className="g3-map-grid"><label>父任务调用上限<input type="number" min={2} max={50} value={scopeCalls} onChange={e=>setScopeCalls(+e.target.value)}/></label><label>父任务字符上限<input type="number" min={1} max={500000} value={scopeChars} onChange={e=>setScopeChars(+e.target.value)}/></label></div></>}
    <small>这里只建立范围，不调用模型。实际拓展只外发目标和所选焦点标题及 Skill 指令，不发送个人原始笔记；同一图需要完全相同的星系集合。</small>
    <button type="button" data-testid="v2r-g3-map-scope" disabled={!profileReady||scopeMode==='existing'&&!scopeInput.trim()||scopeMode==='create'&&(!int(scopeCalls,2,50)||!int(scopeChars,1,500000))} onClick={establishScope}>{scopeMode==='existing'?'核验现有父范围':'建立明确范围'}</button></fieldset>
   </details>
  </section>
  {scope&&scopeFresh&&<section className="g3-map-card"><h4>2 · 选择或拓展目标</h4>
   <fieldset disabled={frozen}><label>候选图<select value={graphId} onChange={e=>pickGraph(e.target.value)}><option value="">新知识拓展图</option>{graphs.map(g=><option key={g.id} value={g.id}>{g.goal} · v{g.version} · {g.nodes.length} 节点</option>)}</select></label>
   <label>学习目标<textarea rows={2} maxLength={500} value={goal} readOnly={!!graph} onChange={e=>{setGoal(e.target.value);setAllowPaid(false)}} placeholder="例如：CSAPP 计算机系统，从高速缓存向未知知识拓展"/></label></fieldset>
   {graph&&<><p data-g3-map-id={graph.id}>实际候选图 v{graph.version} · {graph.nodes.length} 节点 / {graph.edges.length} 条候选关系 {onOpenGraph&&<button type="button" disabled={frozen} onClick={()=>onOpenGraph(graph.id)}>在导航中查看全局图</button>}</p>
   <G3KnowledgeMapView graph={graph} selectedIds={selected} focusIds={focus} onToggleSelected={id=>toggle(id,'import')} onToggleFocus={id=>toggle(id,'focus')} disabled={frozen}/>
   <small>继续拓展选择 1–10 个真实焦点；收录选择可与焦点不同。模型推断并非正式证据或学习掌握。</small></>}
   <fieldset disabled={!!busy||!!preview||!!task&&task.status==='running'||task?.status==='ready'}><legend>生成候选图</legend><details><summary>高级设置：分析方式与预算</summary>
    <label>分析 Skill<select disabled={pendingTask} value={skill} onChange={e=>{setSkill(e.target.value);setAllowPaid(false)}}>{analysisSkills.map(x=><option key={x.id} value={x.id}>{x.name} · v{x.version}</option>)}</select></label>
    <div className="g3-map-grid"><label>本次输入字符上限<input type="number" min={1} max={Math.min(500000,scope.remainingInputChars)} value={chars} onChange={e=>setChars(+e.target.value)}/></label><label>本次输出 Token 上限<input type="number" min={64} max={50000} value={output} onChange={e=>setOutput(+e.target.value)}/></label><label>超时秒数<input type="number" min={1} max={60} value={timeout} onChange={e=>setTimeoutSeconds(+e.target.value)}/></label><label>费用上限（分，选填）<input type="number" min={0} max={100000000} value={fee} onChange={e=>setFee(e.target.value)}/></label></div>
    <small>一次最多 2 次调用，单分支；费用由真实服务和全局预算共同约束。</small></details>{profile?.mode==='online'&&!preview?.authorizedGrantId&&<label className="g3-map-check"><input type="checkbox" checked={allowPaid} onChange={e=>setAllowPaid(e.target.checked)}/>明确允许本次在线付费调用</label>}
    {task?.status==='paused'?<button type="button" disabled={!budgetValid||!profileReady||!run||scope.id===run.scopeId||key(scope.galaxyIds)!==key(run.galaxyIds)} onClick={()=>prepare(true)}>为原拓展任务重新预览</button>:<button type="button" data-testid="v2r-g3-map-expand-preview" disabled={!canGenerate||frozen} onClick={()=>prepare()}>{graph?'预览继续拓展':'预览生成知识拓展图'}</button>}
   </fieldset>
   {preview&&<section className="g3-map-preview" data-testid="v2r-g3-map-preview"><h4>发送前确认</h4><p>图版本 {preview.value.version} · {preview.value.model} · {preview.value.service}</p><p><strong>{preview.input.goal}</strong></p><details><summary>查看实际发送内容</summary><pre>{preview.value.prompt}</pre></details><p>真实预算：{preview.value.maxCalls} 次 / {preview.value.maxInputChars} 字符 / {preview.value.maxOutputTokens} Token / {preview.value.timeoutSeconds} 秒。{preview.value.feeUnknown?'费用未知。':preview.input.maxFeeCents!=null?`费用硬上限 ${preview.input.maxFeeCents} 分。`:'受全局配置预算限制。'}</p><GraphBatchNotice metadata={preview.value.graphBatch} tokenBudget={preview.value.maxOutputTokens}/><p>只发送以上目标与焦点、Skill/原生工具协议指令；当前没有生成或写入知识。</p><button type="button" data-testid="v2r-g3-map-start" disabled={!!busy} onClick={start}>{preview.resume?'明确确认恢复任务':'明确确认发送并开始拓展'}</button><button type="button" disabled={!!busy} onClick={()=>{setPreview(undefined);setAllowPaid(false)}}>取消未发送预览</button></section>}
   {task&&<section className="g3-map-task" data-g3-map-task={task.id}><h4>{titles[task.status]}</h4><p>{task.status==='failed'?'这次没有生成可保存的候选图。先核对模型是否支持工具调用，再决定是否重试。':task.status==='running'?'正在根据目标寻找相关概念与关系。':task.status==='ready'?'候选图已生成；保存后可以选点，尚未记为你的学习成果。':''}</p><GraphBatchNotice metadata={task.graphBatch}/><details><summary>查看任务详情与用量</summary><p>任务 {task.id} · v{task.version}</p><p>实际已用 {task.usage?.calls??'尚未报告'} 次调用 / {task.usage?.inputChars??'尚未报告'} 字符 / {task.usage?.outputTokens??'尚未报告'} Token{task.usage?.feeUnknown?' · 费用未知':''}</p>{task.branches.map(b=><p key={b.id}>{b.label} · {b.status}{b.reason?' · '+b.reason:''}</p>)}</details>
    {task.status==='running'&&<button type="button" disabled={!!busy} onClick={()=>taskAction('pause')}>暂停任务</button>}{['running','paused'].includes(task.status)&&<button type="button" disabled={!!busy} onClick={()=>taskAction('cancel')}>取消任务</button>}
    {task.status==='paused'&&<p>恢复前重新建立相同星系集合的父范围；只有明确重新确认才发起剩余调用。</p>}
    {task.status==='ready'&&<button type="button" data-testid="v2r-g3-map-merge" disabled={!!busy||scope.id!==task.scopeId} onClick={saveGraph}>保存实际候选图</button>}
    <button type="button" disabled={!!busy} onClick={readTask}>重新读取任务状态</button>{!pendingTask&&<button type="button" disabled={!!busy} onClick={()=>{setTask(undefined);setRun(undefined)}}>{task.status==='failed'?'调整后重新预览':'返回拓展目标'}</button>}
   </section>}
  </section>}
  {scope&&scopeFresh&&graph&&<section className="g3-map-card"><h4>3 · 选点进入个人知识</h4><p>已选择 {selected.length} 个候选节点（最多100）。导入只会创建新的待核验知识；候选边、分数和奖励不会写入。</p><fieldset disabled={frozen}><label>目标星球<select value={planet} onChange={e=>setPlanet(e.target.value)}><option value="">选择范围内已有星球</option>{planets.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>{!planets.length&&<small>当前范围无可用个人星球。请在向导建立实际星球，并重新授权对应星系。</small>}
    {scope.changeActions?.includes('domain')?<><small>父任务已明确具备C4收录预览权限，最终审批仍独立。</small><button type="button" onClick={()=>importGrant(false)}>撤回收录预览权限</button></>:<button type="button" disabled={!selected.length||!planet} onClick={()=>importGrant(true)}>明确授权本父任务生成收录预览</button>}
    <button type="button" data-testid="v2r-g3-map-import-preview" disabled={!selected.length||!planets.some(p=>p.id===planet)||!scope.changeActions?.includes('domain')} onClick={importing}>预览所选知识收录</button></fieldset></section>}
 </section>
}
function DirectMapPanel({path,token,bodies,visible,target,profile,refreshRevision,onGraphsChanged,onOpenDomain,onOpenAISettings,onOpenGraph}:Omit<G3KnowledgeMapPanelProps,'workspaceIdentity'>&{profile:GuideSettings}){
 const [rows,setRows]=useState<KnowledgeMapGraph[]>([]),[graphId,setGraphId]=useState(''),[selected,setSelected]=useState<string[]>([]),[focus,setFocus]=useState<string[]>([]),[planet,setPlanet]=useState('')
 const [busy,setBusy]=useState(false),[error,setError]=useState(''),[status,setStatus]=useState(''),[task,setTask]=useState<C5Task>()
 const current=useRef<AbortController|undefined>(undefined),lastRequest=useRef<{binding:string;key:string}|undefined>(undefined)
 const graph=rows.find(g=>g.id===graphId),enabled=profile.directEnabled&&profile.nativeTools==='supported'
 const planets=bodies.filter(b=>safePlanet(b,bodies)&&graph&&(!graph.galaxyIds.length||graph.galaxyIds.includes(b.parent)))
 useEffect(()=>{if(!visible)return;const c=new AbortController();void readDirectMaps({path,token,signal:c.signal}).then(values=>{
  if(c.signal.aborted)return;setRows(values);setGraphId(old=>values.some(g=>g.id===target?.graphId)?target!.graphId!:values.some(g=>g.id===old)?old:values[0]?.id??'')
 }).catch(e=>{if(!c.signal.aborted)setError(errorText(e))})
 return()=>c.abort()},[path,token,visible,refreshRevision,target?.graphId])
 useEffect(()=>{setSelected([]);setFocus([]);setPlanet('')},[graphId])
 useEffect(()=>()=>current.current?.abort(),[])
 function toggle(id:string,isFocus:boolean){if(busy||!graph?.nodes.some(n=>n.id===id))return;const setter=isFocus?setFocus:setSelected;setter(old=>old.includes(id)?old.filter(v=>v!==id):old.length<(isFocus?10:100)?[...old,id]:old)}
 async function expand(){
  if(!graph||!focus.length||!enabled||busy||current.current)return
  const pinned=graph,chosen=[...focus],binding=JSON.stringify([graph.id,graph.version,chosen])
  if(lastRequest.current?.binding!==binding)lastRequest.current={binding,key:crypto.randomUUID()}
  const c=new AbortController();current.current=c;setBusy(true);setError('');setStatus('正在寻找相关知识…')
  try{
   const a={path,token,signal:c.signal};let actual=await expandDirectMap(a,{graphId:pinned.id,version:pinned.version,focus:chosen,requestKey:lastRequest.current.key});setTask(actual)
   while(actual.status==='running'&&!c.signal.aborted){await new Promise(resolve=>window.setTimeout(resolve,350));actual=await readC5(a,actual.id);if(!c.signal.aborted)setTask(actual)}
   if(c.signal.aborted)return
   if(actual.status!=='ready'){lastRequest.current=undefined;throw Error('本次拓展未成功，原图已保留。可再次选择节点重试。')}
   const saved=await mergeKnowledgeExpansion(a,actual,pinned.id);if(c.signal.aborted)return
   setRows(old=>old.map(g=>g.id===saved.id?saved:g));setFocus([]);setSelected([]);setTask(undefined);lastRequest.current=undefined;setStatus('已新增候选知识，选择需要学习的节点即可收录。');onGraphsChanged?.()
  }catch(e){if(!c.signal.aborted)setError(errorText(e))}
  finally{if(current.current===c){current.current=undefined;if(!c.signal.aborted)setBusy(false)}}
 }
 async function importing(){
  if(!graph||!selected.length||!planets.some(p=>p.id===planet)||busy||current.current)return
  const c=new AbortController();current.current=c;setBusy(true);setError('')
  try{const result=await importDirectMap({path,token,signal:c.signal},{graphId:graph.id,version:graph.version,selected:[...selected],planetId:planet});if(!c.signal.aborted)onOpenDomain(result.proposalId)}
  catch(e){if(!c.signal.aborted)setError(errorText(e))}
  finally{if(current.current===c){current.current=undefined;if(!c.signal.aborted)setBusy(false)}}
 }
 return <section className="g3-map-panel" data-testid="v2r-g3-direct-panel">
  <header><h3>AI 知识拓展图</h3><p>探索未知知识和联系，再选择有用的知识加入个人星图。</p></header>
  {error&&<p role="alert" className="g3-map-error">{error}</p>}{status&&<p role="status">{status}</p>}
  {rows.length===0?<p>还没有候选图。在向导中说出你想了解的领域，即可生成第一张图。</p>:<label>选择知识图<select value={graphId} disabled={busy} onChange={e=>{setGraphId(e.target.value);setStatus('');setError('')}}>{rows.map(g=><option key={g.id} value={g.id}>{g.goal}</option>)}</select></label>}
  {graph&&<><p>{graph.nodes.length} 个候选知识 · {graph.edges.length} 条候选关系</p>
   <G3KnowledgeMapView graph={graph} selectedIds={selected} focusIds={focus} onToggleSelected={id=>toggle(id,false)} onToggleFocus={id=>toggle(id,true)} disabled={busy}/>
   <section className="g3-map-card"><h4>继续探索</h4><p>选择想深入的节点（已选 {focus.length} 个）。</p>
    <button type="button" data-testid="v2r-g3-direct-expand" disabled={busy||!enabled||!focus.length} onClick={()=>void expand()}>拓展所选知识</button>
    {!enabled&&onOpenAISettings&&<button type="button" onClick={onOpenAISettings}>配置 AI 服务</button>}
   </section>
   <section className="g3-map-card"><h4>加入个人星图</h4><p>已选 {selected.length} 个知识；确认后进入待建状态，不代表已掌握。</p>
    <label>目标星球<select value={planet} disabled={busy} onChange={e=>setPlanet(e.target.value)}><option value="">选择星球</option>{planets.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
    {!planets.length&&<p>先让向导创建一个目标星球，然后收录知识。</p>}
    <button type="button" data-testid="v2r-g3-direct-import" disabled={busy||!selected.length||!planets.some(p=>p.id===planet)} onClick={()=>void importing()}>加入所选知识</button>
   </section>
  </>}
  {task?.status==='running'&&<button type="button" disabled={!busy} onClick={async()=>{try{await changeC5({path,token},task,'cancel');setStatus('已请求取消，等待任务结束。')}catch(e){setError(errorText(e))}}}>取消拓展</button>}
 </section>
}
export const G3KnowledgeMapFlow=G3KnowledgeMapPanel
