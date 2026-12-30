import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import type {Body} from './BodyEditor'
import {readG3GraphBatch,type KnowledgeMapGraph} from './G3KnowledgeMapClient'
import {G3KnowledgeMapPanel} from './G3KnowledgeMapPanel'
import {g3KnowledgeMapIntent} from './G3KnowledgeMapIntent'

vi.mock('./G3KnowledgeMapView',()=>({G3KnowledgeMapView:(p:{graph:KnowledgeMapGraph;onToggleSelected:(id:string)=>void;onToggleFocus:(id:string)=>void;selectedIds:string[];focusIds:string[];disabled?:boolean})=><div>{p.graph.nodes.map(n=><div key={n.id}><span>{n.title}</span><button disabled={p.disabled} onClick={()=>p.onToggleSelected(n.id)}>收录 {n.title}</button><button disabled={p.disabled} onClick={()=>p.onToggleFocus(n.id)}>拓展 {n.title}</button></div>)}</div>}))
const bodies:Body[]=[{id:'g',name:'计算机',kind:'星系',parent:'',x:0,y:0,color:'#112233'},{id:'p',name:'CSAPP',kind:'天体',celestial:'行星',parent:'g',x:0,y:0,color:'#112233'}]
const basis={taskId:'task1',version:1,modelSuggested:true as const,source:'模型推断',reason:'候选说明',uncertainty:'尚未核验'}
const graph:KnowledgeMapGraph={id:'map1',goal:'CSAPP',galaxyIds:['g'],version:1,nodes:[{id:'n1',title:'高速缓存',...basis},{id:'n2',title:'矩阵分块',...basis}],edges:[{id:'e1',sourceId:'n1',targetId:'n2',kind:'类比',...basis}],history:[{version:1,taskId:'task1',model:'synthetic',skillId:'builtin:analysis',skillVersion:1,focus:[],at:123,changes:[]}]}
const scope={id:'scope1',label:'现有合成范围',galaxyIds:['g'],noteIds:[],parentId:null,remainingCalls:8,remainingInputChars:200000,model:'synthetic',service:'loopback',active:true,changeActions:[] as string[]}
const task={id:'task1',status:'ready',version:2,scopeId:'scope1',skillId:'builtin:analysis',skillVersion:1,mode:'planning',branches:[{id:'expand',label:'知识拓展',model:'synthetic',status:'ready',candidateIds:[]}],items:[],missing:[],usage:{calls:2,inputChars:100,outputTokens:300}}
afterEach(()=>{cleanup();vi.unstubAllGlobals()})

test('explicit natural map requests route separately, explanatory and negated requests do not',()=>{
 expect(g3KnowledgeMapIntent('帮我生成 CSAPP 全局知识图')).toBe('generate')
 expect(g3KnowledgeMapIntent('继续拓展 AI知识拓展图')).toBe('continue')
 expect(g3KnowledgeMapIntent('查看全局知识图')).toBe('open')
 expect(g3KnowledgeMapIntent('如何生成全局知识图？')).toBe('none')
 expect(g3KnowledgeMapIntent('不要生成知识拓展图')).toBe('none')
 expect(g3KnowledgeMapIntent('梳理CSAPP知识点')).toBe('none')
})

const batch={outputCap:2800,minNodes:4,maxNodes:12,maxEdges:18,sourceMaxChars:100,reasonMaxChars:120,uncertaintyMaxChars:80,focusCount:0,coverage:'incremental' as const,message:'本批是有限探索'}
test('batch metadata must be internally consistent before any numeric limit is shown',()=>{
 expect(readG3GraphBatch(batch)).toEqual(batch)
 const boundary={...batch,outputCap:50000,minNodes:50,maxNodes:50,maxEdges:100,sourceMaxChars:500,reasonMaxChars:500,uncertaintyMaxChars:500,focusCount:10}
 expect(readG3GraphBatch(boundary)).toEqual(boundary)
 for(const invalid of [undefined,null,[],{...batch,coverage:'complete'},{...batch,minNodes:0},{...batch,minNodes:13},{...batch,maxNodes:0},{...batch,maxNodes:51},{...batch,maxEdges:-1},{...batch,maxEdges:0},{...batch,maxEdges:101},{...batch,maxEdges:'18'},{...batch,outputCap:1.2},{...batch,outputCap:50001},{...batch,sourceMaxChars:0},{...batch,sourceMaxChars:501},{...batch,reasonMaxChars:NaN},{...batch,reasonMaxChars:501},{...batch,uncertaintyMaxChars:0},{...batch,uncertaintyMaxChars:501},{...batch,focusCount:-1},{...batch,focusCount:11},{...batch,maxEdges:4,focusCount:5},{...batch,message:''},{maxNodes:12,maxEdges:18}])
  expect(readG3GraphBatch(invalid)).toBeUndefined()
})
test.each([
 {label:'legacy',metadata:undefined,visible:false},
 {label:'valid incremental batch',metadata:batch,visible:true},
 {label:'invalid metadata',metadata:{...batch,maxEdges:-1},visible:false},
])('real API sequence remains explicit and safe ($label): scope, preview, confirmed start, merge, continuing focus, and pending-only C4 handoff',async({metadata,visible})=>{
 let saved=false,granted=false,revoked=false
 const calls:{route:string,body:Record<string,unknown>}[]=[]
 const fetch=vi.fn(async(url:string,init?:RequestInit)=>{
  const u=new URL(url,'http://localhost'),route=u.pathname,data=init?.body?JSON.parse(String(init.body)):{}
  calls.push({route,body:data})
  if(route.endsWith('/guide/settings'))return Response.json({mode:'local',model:'synthetic',configured:true,nativeTools:'supported',endpoint:'http://127.0.0.1:99/v1'})
  if(route.endsWith('/guide/skills'))return Response.json({skills:[{id:'builtin:analysis',version:1,name:'分析',builtin:true,capabilities:['analyze_candidates']}],capabilities:[]})
  if(route.endsWith('/guide/scopes'))return Response.json(scope)
  if(route.endsWith('/guide/scopes/scope1'))return revoked?Response.json({detail:'父范围已撤回'},{status:403}):Response.json({...scope,changeActions:granted?['domain']:[]})
  if(route.endsWith('/knowledge-map/graphs'))return Response.json(saved?[graph]:[])
  if(route.endsWith('/knowledge-map/preview'))return Response.json({...data,mode:'planning',graphId:'map1',previewToken:'preview1',model:'synthetic',service:'loopback',maxCalls:2,maxConcurrent:1,expiresAt:Date.now()/1000+300,prompt:JSON.stringify({goal:data.goal,focus:data.focus}),branches:[{id:'expand',label:'知识拓展',query:'下一层',model:'synthetic',fragments:[]}],feeUnknown:false,graphBatch:metadata})
  if(route.endsWith('/analysis/start'))return Response.json({...task,graphBatch:metadata})
  if(route.endsWith('/knowledge-map/merge')){saved=true;return Response.json(graph)}
  if(route.endsWith('/changes/scope-grant')){granted=true;return Response.json({scopeId:'scope1',active:true,actions:['domain']})}
  if(route.endsWith('/knowledge-map/import-preview'))return Response.json({proposalId:'c4-1',version:1,origin:'native',status:'preview',mode:'domain',scopeId:'scope1',selected:['galaxy','planet','n1'],items:[]})
  throw Error(`unexpected ${route}`)
 });vi.stubGlobal('fetch',fetch)
 const onDomain=vi.fn(),onScope=vi.fn(),onGraph=vi.fn()
 const panel=(refreshRevision=0)=><G3KnowledgeMapPanel path="C:/isolated" token="fixture" workspaceIdentity="fixture-a" bodies={bodies} target={{goal:'CSAPP'}} refreshRevision={refreshRevision} onOpenDomain={onDomain} onScopeChanged={onScope} onOpenGraph={onGraph}/>
 const view=render(panel())
 const routes=(ending:string)=>calls.filter(c=>c.route.endsWith(ending))
 const establish=await screen.findByTestId('v2r-g3-map-scope')
 await waitFor(()=>expect((establish as HTMLButtonElement).disabled).toBe(false))
 fireEvent.click(screen.getByRole('checkbox',{name:'计算机'}));fireEvent.click(establish)
 const firstPreview=await screen.findByTestId('v2r-g3-map-expand-preview')
 expect(routes('/guide/scopes')[0].body).toMatchObject({galaxyIds:['g'],noteIds:[]})
 expect(onScope).toHaveBeenCalledWith('scope1')
 expect(routes('/analysis/start')).toHaveLength(0)
 fireEvent.click(firstPreview)
 const confirm=await screen.findByTestId('v2r-g3-map-preview')
 const checkBatch=(withinCard:ReturnType<typeof within>)=>{
  const notice=withinCard.queryByTestId('v2r-g3-map-graph-batch')
  if(visible){expect(notice?.textContent).toContain('并非完整知识图');expect(notice?.textContent).toContain('最多 12 个节点 / 18 条关系');expect(notice?.textContent).toContain('不会自动开启下一批付费调用')}
  else expect(notice).toBeNull()
 }
 checkBatch(within(confirm))
 expect(routes('/knowledge-map/preview')[0].body).toMatchObject({goal:'CSAPP',version:0,focus:[],allowPaid:false})
 expect(routes('/analysis/start')).toHaveLength(0)
 fireEvent.click(within(confirm).getByTestId('v2r-g3-map-start'))
 const merge=await screen.findByTestId('v2r-g3-map-merge')
 checkBatch(within(merge.closest('section')!))
 expect(routes('/knowledge-map/merge')).toHaveLength(0)
 expect(routes('/analysis/start')[0].body).toMatchObject({previewToken:'preview1'})
 fireEvent.click(merge)
 const focus=await screen.findByRole('button',{name:'拓展 高速缓存'})
 expect(routes('/knowledge-map/merge')[0].body).toMatchObject({taskId:'task1',version:2})
 fireEvent.click(screen.getByRole('button',{name:'在导航中查看全局图'}));expect(onGraph).toHaveBeenCalledWith('map1')
 fireEvent.click(focus);fireEvent.click(screen.getByTestId('v2r-g3-map-expand-preview'))
 await screen.findByTestId('v2r-g3-map-preview')
 expect(routes('/knowledge-map/preview')[1].body).toMatchObject({version:1,focus:['n1']})
 fireEvent.click(screen.getByRole('button',{name:'取消未发送预览'}));expect(routes('/analysis/start')).toHaveLength(1)
 fireEvent.click(screen.getByRole('button',{name:'收录 高速缓存'}))
 fireEvent.change(screen.getByRole('combobox',{name:'目标星球'}),{target:{value:'p'}})
 expect((screen.getByTestId('v2r-g3-map-import-preview') as HTMLButtonElement).disabled).toBe(true)
 fireEvent.click(screen.getByRole('button',{name:'明确授权本父任务生成收录预览'}))
 await waitFor(()=>expect((screen.getByTestId('v2r-g3-map-import-preview') as HTMLButtonElement).disabled).toBe(false))
 expect(routes('/knowledge-map/import-preview')).toHaveLength(0)
 fireEvent.click(screen.getByTestId('v2r-g3-map-import-preview'))
 await waitFor(()=>expect(onDomain).toHaveBeenCalledWith('c4-1'))
 expect(routes('/knowledge-map/import-preview')[0].body).toMatchObject({scopeId:'scope1',graphId:'map1',version:1,selected:['n1'],planetId:'p'})
 expect(calls.some(c=>c.route.endsWith('/confirm'))).toBe(false)
 revoked=true;view.rerender(panel(1))
 expect(screen.queryByText('高速缓存')).toBeNull() // immediately mask the prior scope while rechecking
 await waitFor(()=>expect(onScope).toHaveBeenLastCalledWith(undefined))
 expect(screen.queryByText('高速缓存')).toBeNull()
 expect(routes('/analysis/start')).toHaveLength(1)
})

test('direct graph flow: one expand action and one explicit planet selection, no grant screens',async()=>{
 const directGraph={...graph,galaxyIds:[]},changed={...directGraph,version:2,history:[...graph.history,{...graph.history[0],taskId:'task2',version:2}]}
 const seen:{route:string;data:any}[]=[],open=vi.fn()
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
   const route=new URL(input,'http://localhost').pathname,data=init?.body?JSON.parse(String(init.body)):{}
   seen.push({route,data})
   if(route.endsWith('/guide/settings'))return Response.json({mode:'local',configured:true,nativeTools:'supported',directManaged:true,directEnabled:true,model:'synthetic'})
   if(route.endsWith('/guide/skills'))return Response.json({skills:[]})
   if(route.endsWith('/direct/catalog'))return Response.json([directGraph])
   if(route.endsWith('/direct/expand'))return Response.json({graphId:'map1',version:1,task:{...task,id:'task2'}})
   if(route.endsWith('/knowledge-map/merge'))return Response.json(changed)
   if(route.endsWith('/direct/import-preview'))return Response.json({proposalId:'direct-plan',version:1,origin:'native',status:'preview',mode:'domain',scopeId:'internal',selected:['n1'],items:[]})
   return Response.json({}, {status:404})
 }))
 render(<G3KnowledgeMapPanel path="D:/fixture" token="t" workspaceIdentity="fixture" bodies={bodies} target={{graphId:'map1',version:1}} onOpenDomain={open}/>)
 await screen.findByTestId('v2r-g3-direct-panel');await screen.findByText('高速缓存')
 expect(screen.queryByTestId('v2r-g3-map-scope')).toBeNull();expect(seen.filter(x=>x.route.endsWith('/direct/expand'))).toHaveLength(0)
 fireEvent.click(screen.getByRole('button',{name:'拓展 高速缓存'}));fireEvent.click(screen.getByTestId('v2r-g3-direct-expand'))
 await screen.findByText('已新增候选知识，选择需要学习的节点即可收录。')
 expect(seen.find(x=>x.route.endsWith('/direct/expand'))?.data).toMatchObject({graphId:'map1',version:1,focus:['n1']})
 fireEvent.click(screen.getByRole('button',{name:'收录 高速缓存'}));fireEvent.change(screen.getByLabelText('目标星球'),{target:{value:'p'}});fireEvent.click(screen.getByTestId('v2r-g3-direct-import'))
 await waitFor(()=>expect(open).toHaveBeenCalledWith('direct-plan'))
 expect(seen.find(x=>x.route.endsWith('/direct/import-preview'))?.data).toMatchObject({graphId:'map1',version:2,selected:['n1'],planetId:'p'})
 expect(seen.some(x=>x.route.endsWith('/guide/scopes')||x.route.endsWith('/changes/scope-grant')||x.route.endsWith('/agent/grants'))).toBe(false)
})
