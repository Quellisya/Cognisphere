import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {D3NoteRelationsPanel} from './D3NoteRelationsPanel'
import {D4ReclassificationPanel} from './D4ReclassificationPanel'
import type {Body} from './BodyEditor'
import type {KnowledgePlot} from './V2RSurfaceClient'
import type {D4ClassificationRequest,D4ClassificationPreview,D4History,D4HistoryPort} from './D4ReclassificationClient'
const path='C:/isolated-d34',version='a'.repeat(64)
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
type Call={route:string;body:Record<string,unknown>}
function stub(handler:(route:string,body:Record<string,any>)=>Response|Promise<Response>){
 const log:Call[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const route=new URL(input,'http://localhost').pathname,body=init?.body?JSON.parse(String(init.body)):{}
  log.push({route,body});return handler(route,body)
 }))
 return log
}
const body=(id:string,name:string,parent=''):Body=>({id,name,parent,kind:parent?'天体':'星系',...(parent?{celestial:'行星' as const}:{}),x:15,y:25,color:'#88aacc'})
const bodies=[body('g1','计算机'),body('g2','数学'),body('p1','CSAPP','g1'),body('p2','线性代数','g2')]
const plot=(id:string,planetId:string,name:string):KnowledgePlot=>({id,knowledgeId:'k-'+id,noteId:'note-'+id,sourceNoteId:'note-'+id,noteIds:['note-'+id],planetId,
 regionId:'r',cityId:'c',districtId:'d',x:40,z:-64,name,status:'pending',stage:0,sourceMissing:false,recipe:{version:1,artRevision:2,seed:1,archetype:'arcade',style:'jade'}})
const plots=[plot('a','p1','缓存'),plot('b','p1','虚拟内存'),plot('c','p2','矩阵')]
const nav={workspaceId:'ws',revision:1,planets:bodies.filter(b=>b.parent),plots,links:[],references:[],routes:[]}
const emptyHistory:D4History={ports:[],environmentHistory:[],appearanceHistory:[]}
function preview(req:D4ClassificationRequest):D4ClassificationPreview{
 return {mode:req.mode,previewToken:'x'.repeat(64),blocking:[],migrations:req.moves.map(m=>{const p=plots.find(p=>p.id===m.plotId)!;return {plotId:p.id,knowledgeId:p.knowledgeId,noteId:p.noteId,name:p.name,fromPlanetId:p.planetId,toPlanetId:m.targetPlanetId,
   oldPosition:{x:p.x,z:p.z},position:{x:m.targetX??p.x,z:m.targetZ??p.z},positionChanged:!!m.targetX,sourceVersion:version}}),
 impact:{notes:[],references:[],relationships:[],plans:[],projects:[],evidence:[],relationshipEvidence:[]},preservesHistory:true}
}
it('D4 preview cancel is real and requires a new key; explicit confirm preserves exact identities',async()=>{
 let request:D4ClassificationRequest|undefined,report:D4ClassificationPreview|undefined
 const calls=stub((route,data)=>{
  if(route==='/api/v2/surface/navigation')return Response.json(nav)
  if(route.endsWith('/reclassification/history'))return Response.json(emptyHistory)
  if(route.endsWith('/reclassification/preview')){request=data as D4ClassificationRequest;report=preview(request);return Response.json(report)}
  if(route.endsWith('/reclassification/cancel'))return Response.json({cancelled:true,requestKey:data.requestKey})
  if(route.endsWith('/reclassification/confirm'))return Response.json({mode:request!.mode,changeId:'migration-actual',bodies,migrations:report!.migrations})
  return Response.json({detail:'Unexpected route'}, {status:404})
 })
 const apply=vi.fn()
 render(<D4ReclassificationPanel path={path} token="test" workspaceIdentity="instance" bodies={bodies} target={{plotId:'a'}} onApplied={apply}/>)
 const start=await screen.findByRole<HTMLButtonElement>('button',{name:'预览重新归类'})
 fireEvent.change(screen.getByLabelText('目标星球'),{target:{value:'p2'}})
 fireEvent.change(screen.getByLabelText('归类原因'),{target:{value:'明确迁移后保留旧址'}})
 expect(start.disabled).toBe(false);fireEvent.click(start)
 await screen.findByRole('region',{name:'实际变更预览'})
 expect(calls.some(c=>c.route.endsWith('/confirm'))).toBe(false)
 const first=calls.find(c=>c.route.endsWith('/preview'))!.body
 expect(first).toMatchObject({mode:'move',path,moves:[{plotId:'a',targetPlanetId:'p2'}]})
 fireEvent.click(screen.getByRole('button',{name:'取消预览'}))
 await screen.findByText('已取消此预览，没有提交业务变更。')
 expect(calls.find(c=>c.route.endsWith('/cancel'))?.body).toEqual({path,requestKey:first.requestKey,previewToken:'x'.repeat(64)})
 fireEvent.click(start)
 const confirm=await screen.findByRole('button',{name:'确认重新归类'})
 const second=calls.filter(c=>c.route.endsWith('/preview')).at(-1)!.body
 expect(second.requestKey).not.toBe(first.requestKey)
 fireEvent.click(confirm);await waitFor(()=>expect(apply).toHaveBeenCalledWith(expect.objectContaining({changeId:'migration-actual',migrations:[expect.objectContaining({plotId:'a',knowledgeId:'k-a',noteId:'note-a'})]})))
 expect(calls.find(c=>c.route.endsWith('/confirm'))?.body).toEqual({...second,previewToken:'x'.repeat(64)})
})
it('D4 splits selected real plots into an explicitly named new planet, no formal write until confirmation',async()=>{
 const calls=stub((route,data)=>{
  if(route==='/api/v2/surface/navigation')return Response.json(nav)
  if(route.endsWith('/reclassification/history'))return Response.json(emptyHistory)
  if(route.endsWith('/reclassification/preview'))return Response.json(preview(data as D4ClassificationRequest))
  return Response.json({detail:'Unexpected route'}, {status:404})
 })
 render(<D4ReclassificationPanel path={path} token="test" workspaceIdentity="instance" bodies={bodies} target={{plotId:'a'}}/>)
 await screen.findByRole('button',{name:'预览重新归类'})
 fireEvent.change(screen.getByLabelText('操作类型'),{target:{value:'split'}})
 fireEvent.change(screen.getByLabelText('目标星球'),{target:{value:'new'}})
 fireEvent.change(screen.getByLabelText('所属星系'),{target:{value:'g2'}})
 fireEvent.change(screen.getByLabelText('新行星名称'),{target:{value:'计算数学'}})
 fireEvent.change(screen.getByLabelText('新行星环境'),{target:{value:'rocky-highland'}})
 fireEvent.change(screen.getByLabelText('归类原因'),{target:{value:'把现有一项归入独立主题'}})
 fireEvent.click(screen.getByRole('button',{name:'预览重新归类'}))
 await screen.findByRole('region',{name:'实际变更预览'})
 expect(calls.find(c=>c.route.endsWith('/preview'))?.body).toMatchObject({mode:'split',moves:[{plotId:'a',targetPlanetId:'new'}],newPlanet:{galaxyId:'g2',name:'计算数学',visualType:'rocky-highland'}})
 expect(calls.some(c=>c.route.endsWith('/confirm'))).toBe(false)
})
it('D4 navigates exact historical IDs, no guessed positions or formal edge requests',async()=>{
 const port:D4HistoryPort={id:'old-a',changeId:'receipt',at:'2026-12-26',reason:'迁移',plotId:'a',knowledgeId:'k-a',noteId:'note-a',fromPlanetId:'p1',from:{x:4,z:-64},toPlanetId:'p2',to:{x:40,z:-64},current:{planetId:'p2',x:40,z:-64},sourceGone:false,sourceArchived:false,status:'available'}
 const calls=stub(route=>route==='/api/v2/surface/navigation'?Response.json(nav):Response.json({...emptyHistory,ports:[port]}))
 const locate=vi.fn()
 render(<D4ReclassificationPanel path={path} token="test" workspaceIdentity="instance" bodies={bodies} target={{tab:'history'}} onLocateHistory={locate}/>)
 fireEvent.click(await screen.findByRole('button',{name:'查看历史原址'}));fireEvent.click(screen.getByRole('button',{name:'前往当前地块'}))
 expect(locate.mock.calls).toEqual([['old-a','origin'],['old-a','current']])
 expect(calls.every(c=>c.route==='/api/v2/surface/navigation'||c.route.endsWith('/history'))).toBe(true)
})
it('D3 differentiates literal mentions, authored links, same-ID candidates and actual relations while withholding unauthorized endpoints',async()=>{
 const original={id:'a',body:'# 缓存\n普通提及矩阵算法。另见[稳定引用](note:c)。\n`[伪引用](note:denied)`',source:'原文',expected_version:version}
 const detail={note:original,resolvedId:'a',references:[{plotId:'pa',knowledgeId:'ka',planetId:'p1',name:'缓存',primary:true}],versions:[],attachments:[],galaxyIds:['g1'],planetIds:['p1'],strict:false,agentReadable:true,shareEligible:false}
 const hit=(noteId:string,title:string,agentReadable=true)=>({noteId,title,source:'本地',version,kind:'personal',agentReadable,strict:false,shareEligible:false,excerpt:'',galaxyIds:[],planetIds:[],plotIds:[]})
 const candidate={id:'suggestion-real',revision:2,kind:'cross-domain-reference',status:'pending',claim:'明示原文引用候选',conditions:'当前来源',endpoints:[{noteId:'a',knowledgeId:'ka',title:'缓存',planetIds:['p1']}],evidence:[],canPreview:false,blocking:[]}
 const calls=stub(route=>{
  if(route==='/api/v2/library/note/a')return Response.json(detail)
  if(route==='/api/v2/library/search')return Response.json({results:[hit('a','缓存'),hit('b','矩阵算法'),hit('c','参考笔记'),hit('d','正式概念'),hit('denied','不应披露的标题',false)],omitted:0})
  if(route==='/api/v2/changes/relations')return Response.json({relations:[{id:'actual',node:'a',target:'d',kind:'应用',status:'confirmed',evidence:[]},{id:'hidden',node:'a',target:'denied',kind:'依赖',status:'confirmed',evidence:[]}]})
  if(route.endsWith('/suggestions/query'))return Response.json({items:[candidate],nextCursor:null,total:1})
  return Response.json({detail:'Unexpected route'}, {status:404})
 })
 const openReference=vi.fn(),openSuggestion=vi.fn(),openRelation=vi.fn()
 const {container}=render(<D3NoteRelationsPanel path={path} token="t" workspaceIdentity="instance" target={{noteId:'a',expectedVersion:version}} onOpenReference={openReference} onOpenSuggestion={openSuggestion} onOpenRelation={openRelation}/>)
 const mention=await screen.findByText('矩阵算法')
 expect(mention.closest('[data-d3-layer]')?.getAttribute('data-d3-layer')).toBe('mentions')
 expect(mention.closest('button')).toBeNull()
 const ref=container.querySelector('[data-d3-reference="c"]')!
 fireEvent.click(within(ref as HTMLElement).getByRole('button',{name:'打开同一原文'}))
 fireEvent.click(screen.getByRole('button',{name:'查看同一建议'}));fireEvent.click(screen.getByRole('button',{name:'审阅关系与原始依据'}))
 expect(openReference).toHaveBeenCalledWith('c');expect(openSuggestion).toHaveBeenCalledWith('suggestion-real');expect(openRelation).toHaveBeenCalledWith('actual')
 expect(container.querySelector('[data-d3-reference="denied"]')).toBeNull()
 expect(container.querySelector('[data-d3-relation-id="hidden"]')).toBeNull()
 expect(container.textContent).not.toContain('不应披露的标题')
 expect(calls.find(c=>c.route.endsWith('/suggestions/query'))?.body).toMatchObject({endpointId:'ka'})
 expect(calls.some(c=>c.route.endsWith('/confirm')||c.route.endsWith('/preview'))).toBe(false)
})