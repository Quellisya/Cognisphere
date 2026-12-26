import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import type {Body} from './BodyEditor'
import type {KnowledgeMapGraph} from './G3KnowledgeMapClient'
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

test('real API sequence is explicit: scope, preview, confirmed start, merge, continuing focus, and pending-only C4 handoff',async()=>{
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
  if(route.endsWith('/knowledge-map/preview'))return Response.json({...data,mode:'planning',graphId:'map1',previewToken:'preview1',model:'synthetic',service:'loopback',maxCalls:2,maxConcurrent:1,expiresAt:Date.now()/1000+300,prompt:JSON.stringify({goal:data.goal,focus:data.focus}),branches:[{id:'expand',label:'知识拓展',query:'下一层',model:'synthetic',fragments:[]}],feeUnknown:false})
  if(route.endsWith('/analysis/start'))return Response.json(task)
  if(route.endsWith('/knowledge-map/merge')){saved=true;return Response.json(graph)}
  if(route.endsWith('/changes/scope-grant')){granted=true;return Response.json({scopeId:'scope1',active:true,actions:['domain']})}
  if(route.endsWith('/knowledge-map/import-preview'))return Response.json({proposalId:'c4-1',version:1,origin:'native',status:'preview',mode:'domain',scopeId:'scope1',selected:['galaxy','planet','n1'],items:[]})
  throw Error(`unexpected ${route}`)
 });vi.stubGlobal('fetch',fetch)
 const onDomain=vi.fn(),onScope=vi.fn(),onGraph=vi.fn()
 const panel=(refreshRevision=0)=><G3KnowledgeMapPanel path="C:/isolated" token="fixture" workspaceIdentity="fixture-a" bodies={bodies} target={{goal:'CSAPP'}} refreshRevision={refreshRevision} onOpenDomain={onDomain} onScopeChanged={onScope} onOpenGraph={onGraph}/>
 const view=render(panel())
 const routes=(ending:string)=>calls.filter(c=>c.route.endsWith(ending))
 const establish=screen.getByTestId('v2r-g3-map-scope')
 await waitFor(()=>expect((establish as HTMLButtonElement).disabled).toBe(false))
 fireEvent.click(screen.getByRole('checkbox',{name:'计算机'}));fireEvent.click(establish)
 const firstPreview=await screen.findByTestId('v2r-g3-map-expand-preview')
 expect(routes('/guide/scopes')[0].body).toMatchObject({galaxyIds:['g'],noteIds:[]})
 expect(onScope).toHaveBeenCalledWith('scope1')
 expect(routes('/analysis/start')).toHaveLength(0)
 fireEvent.click(firstPreview)
 const confirm=await screen.findByTestId('v2r-g3-map-preview')
 expect(routes('/knowledge-map/preview')[0].body).toMatchObject({goal:'CSAPP',version:0,focus:[],allowPaid:false})
 expect(routes('/analysis/start')).toHaveLength(0)
 fireEvent.click(within(confirm).getByTestId('v2r-g3-map-start'))
 const merge=await screen.findByTestId('v2r-g3-map-merge')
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
