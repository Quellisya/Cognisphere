import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,within} from '@testing-library/react'
import {NavigationDesk} from './V2RNavigationDesk'
import type {NavigationSnapshot} from './V2RNavigationClient'
import type {KnowledgePlot} from './V2RSurfaceClient'
const make=(id:string,noteId:string):KnowledgePlot=>({id:'plot:'+id,knowledgeId:id,noteId,sourceNoteId:noteId,noteIds:[noteId,'shared'],planetId:'p'+id,regionId:'r',cityId:'c',districtId:'d',x:40,z:-100,name:id,status:'pending',stage:0,sourceMissing:false,recipe:{version:1,artRevision:2,seed:20,archetype:'arcade',style:'jade'}})
const a=make('a','note:a'),b=make('b','note:b'),c=make('c','note:c')
const snapshot:NavigationSnapshot={workspaceId:'w',revision:'r',planets:['a','b','c'].map(id=>({id:'p'+id,name:'planet '+id,parent:'g',kind:'天体',celestial:'行星'})),plots:[a,b,c],links:[{id:'edge',node:'a',target:'b',kind:'依赖'}],references:[{noteId:'shared',name:'Original',ownerKnowledgeId:'a',plotIds:[a.id,b.id,c.id],missing:false}],routes:[{id:'plan',scope:'Actual exam',deadline:'2027-01-01',scheduled:true,steps:[{number:2,nodeId:'b',knowledgeId:'b',plotId:b.id,planetId:b.planetId,name:'b',done:false,skipped:'previous-a',missing:false},{number:4,nodeId:'c',knowledgeId:'c',plotId:c.id,planetId:c.planetId,name:'c',done:false,skipped:'',missing:false}]}]}
const masteryPath='/api/v2/learning/mastery/knowledge/'
function masteryRead(input:string,init?:RequestInit){
 const u=new URL(input,'http://localhost');if(!u.pathname.startsWith(masteryPath))return
 const id=decodeURIComponent(u.pathname.slice(masteryPath.length)),p=snapshot.plots.find(r=>r.knowledgeId===id)
 expect(p).toBeTruthy();expect(u.searchParams.get('scopeId')).toBe(p!.planetId);expect(u.searchParams.get('path')).toBe('C:/p')
 expect((init?.headers as Record<string,string>)?.['X-Session']).toBe('t');expect(init?.method).toBeUndefined();expect(init?.body).toBeUndefined()
 const k={knowledgeId:id,plotId:p!.id,noteId:p!.noteId,title:id,planetId:p!.planetId,weight:null,ruleVersion:null,state:'pending',value:null,criteria:[],availableCriteria:[],stage:0,historicalStage:0,currentState:'pending',practiceCount:0,review:{knownUnits:0,overdue:0}}
 return Response.json({workspaceId:'w',profileInstanceId:null,scopeId:p!.planetId,ruleRevision:0,ruleVersion:null,weightVersion:null,mastery:{status:'pending',value:null,missingWeightIds:[]},coverage:{verified:0,pending:1,total:1,percent:0},exploration:{revision:0,currentStageId:null,stages:[]},knowledgeRows:[k],knowledge:k,candidateOptions:[],planetOptions:[],defaultDimensionWeights:{},ruleHistory:[]})
}
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
test('light projections preserve stable focus, navigate actual edge and learning step, read one shared original in distinct contexts',async()=>{
 const calls:string[]=[];vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{calls.push(input);return masteryRead(input,init)??Response.json(snapshot)}))
 const read=vi.fn(),locate=vi.fn();render(<NavigationDesk path="C:/p" token="t" workspaceId="w" active notes={[]} onRead={read} onLocate={locate}/>)
 fireEvent.click(await screen.findByRole('button',{name:'a'}))
 const desk=screen.getByTestId('v2r-navigation-desk')
 expect(desk.dataset.selectedPlot).toBe(a.id)
 fireEvent.change(screen.getByLabelText('筛选知识'),{target:{value:'a'}})
 fireEvent.click(screen.getByRole('button',{name:'关系网络'}));expect(desk.dataset.selectedPlot).toBe(a.id)
 const graph=screen.getByRole('img',{name:'正式知识关系网络'});expect(graph.querySelector('[data-relation-id="edge"]')?.getAttribute('data-target-knowledge')).toBe('b');expect(graph.querySelector('[data-plot-id="plot:a"]')?.getAttribute('aria-pressed')).toBe('true');expect(graph.querySelector('[data-plot-id="plot:b"]')?.getAttribute('data-context-only')).toBe('true');expect((screen.getByLabelText('筛选知识') as HTMLInputElement).value).toBe('a')
 fireEvent.click(screen.getByRole('button',{name:'列表'}));expect(desk.dataset.selectedPlot).toBe(a.id);expect(within(screen.getByRole('list',{name:'知识列表'})).queryByRole('button',{name:'b'})).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'打开原始笔记 · Original'}));expect(read).toHaveBeenCalledWith('shared',a.id)
 fireEvent.click(screen.getByRole('button',{name:'沿正式关系查看 · b'}));expect(desk.dataset.selectedPlot).toBe(b.id)
 fireEvent.click(screen.getByRole('button',{name:'打开原始笔记 · Original'}));expect(read).toHaveBeenCalledWith('shared',b.id)
 fireEvent.click(screen.getByRole('button',{name:'星图定位 · b'}));expect(locate).toHaveBeenCalledWith(b.planetId,b.id)
 fireEvent.click(screen.getByRole('button',{name:'返回上一处'}));expect(desk.dataset.selectedPlot).toBe(a.id)
 expect(screen.queryByLabelText('活跃学习目标')).toBeNull();fireEvent.click(screen.getByRole('button',{name:'学习路线'}));fireEvent.change(screen.getByLabelText('活跃学习目标'),{target:{value:'plan'}})
 const stage=screen.getByRole('button',{name:'查看阶段 2'});expect(stage.getAttribute('data-stage-number')).toBe('2');expect(stage.textContent).toContain('上一阶段的先修已跳过')
 fireEvent.click(stage);expect(desk.dataset.selectedKnowledge).toBe('b');expect(screen.getByLabelText('阶段详情').textContent).not.toContain('打开原始笔记')
 const stage4=screen.getByRole('button',{name:'查看阶段 4'});expect(stage4.getAttribute('data-stage-number')).toBe('4');fireEvent.click(stage4);expect(desk.dataset.selectedKnowledge).toBe('c');fireEvent.click(screen.getByRole('button',{name:'退出学习聚焦'}));expect(desk.dataset.selectedKnowledge).toBe('a')
 expect(document.querySelector('canvas')).toBeNull();expect(calls.filter(c=>!c.startsWith(masteryPath))).toEqual(['/api/v2/surface/navigation?path=C%3A%2Fp']);expect(calls.some(c=>c.startsWith(masteryPath+'a?'))).toBe(true);expect(calls.some(c=>c.startsWith(masteryPath+'b?'))).toBe(true);expect((await screen.findByTestId('e5-knowledge-mastery')).dataset.knowledgeId).toBe('a')
})
test('reference-only removal uses preview/confirm; owning original cannot be detached',async()=>{
 const calls:{url:string,body?:unknown}[]=[]
 const detached={...b,noteIds:['note:b']}
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
   calls.push({url:input,body:init?.body&&JSON.parse(String(init.body))})
   const mastery=masteryRead(input,init);if(mastery)return mastery
   if(input.endsWith('reference-preview'))return Response.json({previewToken:'receipt',revision:'r',before:b,after:detached})
   if(input.endsWith('/reference'))return Response.json({planetId:b.planetId,revision:'s',plots:[detached],links:[],unplaced:[]})
   return Response.json(snapshot)
 }))
 render(<NavigationDesk path="C:/p" token="t" workspaceId="w" active notes={[]} onRead={()=>{}} onLocate={()=>{}}/>)
 fireEvent.click(await screen.findByRole('button',{name:'a'}));fireEvent.click(screen.getByRole('button',{name:'管理共享引用'}));expect(screen.queryByRole('button',{name:'预览解除引用 · Original'})).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'b'}));fireEvent.click(screen.getByRole('button',{name:'管理共享引用'}));fireEvent.click(screen.getByRole('button',{name:'预览解除引用 · Original'}))
 const preview=await screen.findByTestId('v2r-reference-preview');fireEvent.click(within(preview).getByRole('button',{name:'取消预览'}));expect(calls.filter(c=>!c.url.startsWith(masteryPath))).toHaveLength(2);expect(calls.filter(c=>c.url.startsWith(masteryPath)).every(c=>c.body===undefined)).toBe(true)
 fireEvent.click(screen.getByRole('button',{name:'预览解除引用 · Original'}));fireEvent.click(await screen.findByRole('button',{name:'确认解除引用'}))
 await vi.waitFor(()=>expect(calls.some(c=>c.url.endsWith('/reference'))).toBe(true))
 expect(calls.find(c=>c.url.endsWith('/reference'))?.body).toEqual({path:'C:/p',planetId:b.planetId,plotId:b.id,noteId:'shared',action:'detach',previewToken:'receipt'})
})

test('same-name canonical originals and attach choices disclose actual distinct sources without changing stable IDs',async()=>{
 const refs=[{noteId:'shared',name:'Original',source:'资料甲',ownerKnowledgeId:'a',plotIds:[a.id,b.id],missing:false},{noteId:'other',name:'Original',source:'资料乙',ownerKnowledgeId:'c',plotIds:[a.id,c.id],missing:false}]
 vi.stubGlobal('fetch',vi.fn(async()=>Response.json({...snapshot,references:refs})))
 const read=vi.fn();render(<NavigationDesk path="C:/p" token="t" workspaceId="w" active notes={[{id:'new1',title:'同名待整理',source:'上传甲'},{id:'new2',title:'同名待整理',source:'上传乙'}]} onRead={read} onLocate={()=>{}}/>)
 fireEvent.click(await screen.findByRole('button',{name:'a'}));const first=screen.getByRole('button',{name:/打开原始笔记 · Original · 来源：资料甲/}),second=screen.getByRole('button',{name:/打开原始笔记 · Original · 来源：资料乙/})
 expect(first.closest('li')?.querySelector('[data-reference-source]')?.textContent).toContain('主归属：planet a / a');expect(second.closest('li')?.querySelector('[data-reference-source]')?.textContent).toContain('主归属：planet c / c')
 fireEvent.click(first);fireEvent.click(second);expect(read.mock.calls).toEqual([['shared',a.id],['other',a.id]])
 fireEvent.click(screen.getByRole('button',{name:'管理共享引用'}));expect(screen.getByRole('option',{name:/同名待整理 · 来源：上传甲/}).getAttribute('value')).toBe('new1');expect(screen.getByRole('option',{name:/同名待整理 · 来源：上传乙/}).getAttribute('value')).toBe('new2')
})

test('global expansion presents explicit empty without fabricated nodes, graph layers and zoom are real UI controls',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>Response.json({...snapshot,pendingLinks:[{id:'pending-edge',node:'b',target:'c',kind:'对比',status:'pending'}]})))
 render(<NavigationDesk path="C:/p" token="t" active notes={[]} onRead={()=>{}} onLocate={()=>{}}/>)
 await screen.findByRole('img',{name:'正式知识关系网络'})
 const graph=screen.getByRole('img',{name:'正式知识关系网络'})
 expect(graph.querySelector('[data-pending-relation-id="pending-edge"]')).toBeTruthy()
 expect(graph.querySelector('[data-membership-planet="pa"]')).toBeTruthy()
 fireEvent.click(screen.getByLabelText('待证'));expect(graph.querySelector('[data-pending-relation-id]')).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'放大图谱'}));expect(Number(graph.getAttribute('data-graph-zoom'))).toBeGreaterThan(1)
 fireEvent.click(screen.getByRole('button',{name:'AI 拓展全局图'}));expect(screen.getByTestId('v2r-global-graph-empty')).toBeTruthy()
 expect(screen.queryByRole('img',{name:'正式知识关系网络'})).toBeNull()
})

test('real global graph candidate selection remains preview-only and clears on revoked scope',async()=>{
 const calls:string[]=[];vi.stubGlobal('fetch',vi.fn(async(input:string)=>{calls.push(input);return Response.json(snapshot)}))
 const source={source:'模型推断',reason:'拓展原因',uncertainty:'待核验',modelSuggested:true as const,taskId:'task-1',version:1}
 const graph={id:'g3-1',goal:'CSAPP 拓展',galaxyIds:['g'],version:1,nodes:[{...source,id:'cand-a',title:'缓存'},{...source,id:'cand-b',title:'处理器'}],edges:[{...source,id:'candidate-edge',sourceId:'cand-a',targetId:'cand-b',kind:'先修' as const},{...source,id:'related-edge',sourceId:'cand-a',targetId:'cand-b',kind:'相关' as const}],history:[]}
 const preview=vi.fn(),expand=vi.fn(),read=vi.fn(),locate=vi.fn()
 const base={path:'C:/p',token:'t',active:true,notes:[],onRead:read,onLocate:locate,onExpandGraph:expand,onPreviewGlobalImport:preview}
 const {rerender}=render(<NavigationDesk {...base} globalGraphs={{status:'ready',graphs:[graph]}}/>)
 await screen.findByRole('img',{name:'正式知识关系网络'});fireEvent.click(screen.getByRole('button',{name:'AI 拓展全局图'}))
 const map=screen.getByRole('img',{name:'AI 拓展全局知识图'})
 expect(map.querySelector('[data-candidate-edge-id="candidate-edge"]')).toBeTruthy();expect(map.querySelector('[data-relation-id]')).toBeNull();const related=map.querySelector('[data-candidate-edge-id="related-edge"]');expect(related?.getAttribute('data-kind')).toBe('相关');expect(related?.getAttribute('marker-end')).toBeNull();expect(map.querySelector('[data-candidate-edge-id="candidate-edge"]')?.getAttribute('marker-end')).toBeTruthy();fireEvent.click(screen.getByRole('button',{name:/相关/}));expect(map.querySelector('[data-candidate-edge-id="related-edge"]')).toBeNull();expect(map.querySelector('[data-candidate-edge-id="candidate-edge"]')).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'拓展节点 · 缓存'}));fireEvent.click(screen.getByRole('button',{name:'选入导入预览'}));fireEvent.click(screen.getByRole('button',{name:'设为拓展焦点'}))
 fireEvent.click(screen.getByRole('button',{name:'拓展节点 · 处理器'}));fireEvent.click(screen.getByRole('button',{name:'选入导入预览'}))
 fireEvent.click(screen.getByRole('button',{name:'继续拓展所选焦点'}));expect(expand).toHaveBeenCalledWith('g3-1',['cand-a'])
 fireEvent.click(screen.getByRole('button',{name:'预览导入所选知识（2）'}));expect(preview).toHaveBeenCalledWith('g3-1',1,['cand-a','cand-b']);expect(read).not.toHaveBeenCalled();expect(locate).not.toHaveBeenCalled();expect(calls).toHaveLength(1)
 rerender(<NavigationDesk {...base} globalGraphs={{status:'unconfigured'}}/>);expect(screen.getByTestId('v2r-global-graph-empty')).toBeTruthy();expect(screen.queryByText('CSAPP 拓展')).toBeNull()
})

test('explicit global graph request preserves focus across authorization reload, refuses fallback graph, and returns to prior navigation',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>Response.json(snapshot)))
 const source={source:'模型推断',reason:'拓展原因',uncertainty:'待核验',modelSuggested:true as const,taskId:'task-1',version:1}
 const graph={id:'wanted',goal:'指定拓展目标',galaxyIds:['g'],version:1,nodes:[{...source,id:'cand-a',title:'高速缓存细分候选'}],edges:[],history:[]}
 const other={...graph,id:'other',goal:'不能误选的其他图'}
 const preview=vi.fn(),expand=vi.fn();const base={path:'C:/p',token:'t',active:true,notes:[],onRead:vi.fn(),onLocate:vi.fn(),onExpandGraph:expand,onPreviewGlobalImport:preview}
 const {rerender}=render(<NavigationDesk {...base} globalGraphs={{status:'ready',graphs:[other,graph]}}/>)
 await screen.findByRole('img',{name:'正式知识关系网络'});fireEvent.click(screen.getByRole('button',{name:'a'}))
 const request={graphId:'wanted',serial:1};rerender(<NavigationDesk {...base} openGlobalRequest={request} globalGraphs={{status:'loading'}}/>);expect(screen.queryByRole('img',{name:'AI 拓展全局知识图'})).toBeNull()
 rerender(<NavigationDesk {...base} openGlobalRequest={request} globalGraphs={{status:'ready',graphs:[other,graph]}}/>);expect(screen.getByTestId('v2r-global-graph').dataset.graphId).toBe('wanted')
 fireEvent.click(screen.getByRole('button',{name:'拓展节点 · 高速缓存细分候选'}));fireEvent.click(screen.getByRole('button',{name:'设为拓展焦点'}));fireEvent.click(screen.getByRole('button',{name:'选入导入预览'}))
 rerender(<NavigationDesk {...base} openGlobalRequest={request} globalGraphs={{status:'loading'}}/>);expect(screen.queryByTestId('v2r-global-graph')).toBeNull()
 rerender(<NavigationDesk {...base} openGlobalRequest={request} globalGraphs={{status:'ready',graphs:[other,graph]}}/>);fireEvent.click(screen.getByRole('button',{name:'预览导入所选知识（1）'}));expect(preview).toHaveBeenCalledWith('wanted',1,['cand-a']);fireEvent.click(screen.getByRole('button',{name:'继续拓展所选焦点'}));expect(expand).toHaveBeenCalledWith('wanted',['cand-a'])
 rerender(<NavigationDesk {...base} openGlobalRequest={request} globalGraphs={{status:'error'}}/>);expect(screen.queryByTestId('v2r-global-graph')).toBeNull()
 rerender(<NavigationDesk {...base} openGlobalRequest={request} globalGraphs={{status:'ready',graphs:[other,graph]}}/>);expect((screen.getByRole('button',{name:'预览导入所选知识（0）'}) as HTMLButtonElement).disabled).toBe(true)
 rerender(<NavigationDesk {...base} openGlobalRequest={{graphId:'unknown',serial:2}} globalGraphs={{status:'ready',graphs:[other,graph]}}/>);expect(screen.getByTestId('v2r-global-graph-empty').textContent).toContain('指定拓展图不在当前授权范围');expect(screen.queryByTestId('v2r-global-graph')).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'返回上一处'}));expect(screen.getByTestId('v2r-global-graph').dataset.graphId).toBe('wanted');fireEvent.click(screen.getByRole('button',{name:'返回上一处'}));expect(screen.getByTestId('v2r-navigation-desk').dataset.selectedKnowledge).toBe('a');expect(screen.getByRole('img',{name:'正式知识关系网络'})).toBeTruthy()
})
