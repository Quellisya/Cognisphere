import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {C3ApprovalFlow} from './C3ApprovalFlow'
import type {Body} from './BodyEditor'
import type {C3Item,C3Proposal,C3Relation} from './C3ApprovalClient'

afterEach(()=>{cleanup();vi.unstubAllGlobals()})
const body=(id:string,name:string,parent='',x=20):Body=>({id,name,parent,kind:parent?'天体':'星系',x,y:34,color:'#88ccff'})
const a=body('g','结构星系'),b=body('p','结构行星',a.id,52),other=body('other','独立星系','',78)
const operation=(id:string,after:Body,dependsOn:string[]=[]):C3Item=>({id,group:'天体结构',kind:'body',action:'create',reason:'本地可核验的计划',dependsOn,before:null,after,allowed:true})
const items=[operation('upper',a),operation('child',b,['upper']),operation('free',other)]
const fixtures=(version=1,selected=['upper','child','free'],status:C3Proposal['status']='preview'):C3Proposal=>({proposalId:'plan-c3',version,status,title:'结构批次',origin:'native',scopeId:'scope',expiresAt:Date.now()/1000+100,baseRevision:{star:'1'},selected,items,blocking:[],bodiesBefore:[],bodiesAfter:items.filter(i=>selected.includes(i.id)).map(i=>i.after as Body)})
const renderFlow=(opts:Partial<Parameters<typeof C3ApprovalFlow>[0]>={})=>render(<C3ApprovalFlow path="isolated" token="session" workspaceIdentity="profile-test" bodies={[]} {...opts}/>)
type Row={url:string;body:Record<string,any>}
function mockServer(fn:(request:Row)=>Response|Promise<Response>){
 const journal:Row[]=[]
 vi.stubGlobal('fetch',vi.fn(async (url:string,options:RequestInit)=>{const req={url,body:options.body?JSON.parse(String(options.body)):{}};journal.push(req);return fn(req)}))
 return journal
}
test('map and grouped diff synchronize real stable identity; size and position persist while changing side and deselection',async()=>{
 let plan=fixtures()
 let finish:((response:Response)=>void)|undefined
 const journal=mockServer(({url,body})=>{
  if(url.includes('/proposals?'))return Response.json({proposals:[plan]})
  if(url.includes('/relations?'))return Response.json({relations:[]})
  if(url.includes('/read?'))return Response.json({history:[]})
  if(url.endsWith('/preview')){plan=fixtures(plan.version+1,body.selected);return Response.json(plan)}
  if(url.endsWith('/confirm'))return new Promise(resolve=>{finish=resolve})
  throw Error('Unexpected request '+url)
 })
 const applied=vi.fn();const {container}=renderFlow({proposalId:plan.proposalId,onApplied:applied})
 const map=await screen.findByRole('region',{name:'前后星图对照'})
 fireEvent.click(within(map).getByRole('button',{name:'放大预览'}))
 const svg=within(map).getByRole('group',{name:'实际受影响对象与航道，可用方向键平移'})
 fireEvent.keyDown(svg,{key:'ArrowLeft'})
 const pose=map.getAttribute('data-c3-map-view');expect(pose).toBe('1.25,22,0')
 let node=container.querySelector('[data-c3-map-node="p"]')!
 expect(node.getAttribute('data-absent')).toBe('true')
 fireEvent.click(node)
 expect(container.querySelector('[data-c3-diff-id="child"]')?.getAttribute('data-focused')).toBe('true')
 fireEvent.click(within(map).getByRole('button',{name:'变更后'}))
 expect(map.getAttribute('data-c3-map-view')).toBe(pose)
 node=container.querySelector('[data-c3-map-node="p"]')!
 expect(node.getAttribute('data-absent')).toBe('false')
 fireEvent.click(screen.getByRole('button',{name:'在星图查看 · 独立星系'}))
 expect(container.querySelector('[data-c3-map-node="other"]')?.getAttribute('data-active')).toBe('true')
 fireEvent.click(screen.getByRole('checkbox',{name:/新增 结构星系/}))
 await screen.findByText(/同时撤选 1 项/)
 expect(journal.filter(req=>req.url.endsWith('/preview')).at(-1)?.body).toMatchObject({proposalId:plan.proposalId,expectedVersion:1,selected:['free']})
 expect(map.getAttribute('data-c3-map-view')).toBe(pose)
 expect(container.querySelector('[data-c3-map-node="p"]')?.getAttribute('data-absent')).toBe('true')
 expect((screen.getByRole('checkbox',{name:/新增 结构行星/}) as HTMLInputElement).checked).toBe(false)
 const submit=screen.getByRole('button',{name:'确认所选变更'})
 fireEvent.click(submit);fireEvent.click(submit)
 expect(journal.filter(req=>req.url.endsWith('/confirm'))).toHaveLength(1)
 expect(journal.filter(req=>req.url.endsWith('/confirm'))[0].body).toMatchObject({version:2,requestKey:'c3-plan-c3-2'})
 finish?.(Response.json({changeId:'receipt-1',proposalId:plan.proposalId,version:2,bodies:[other],focusId:other.id,revision:{star:'2'}}))
 await waitFor(()=>expect(applied).toHaveBeenCalledTimes(1))
 expect(await screen.findByText('所选批次已正式提交。')).toBeTruthy()
})

test('old preview conflicts, hides material and explicitly re-previews latest version; restart paused checkpoint has no invented differences',async()=>{
 let plan=fixtures(3)
 let reject=true
 const journal=mockServer(({url,body})=>{
  if(url.includes('/proposals?'))return Response.json({proposals:[plan]})
  if(url.includes('/relations?'))return Response.json({relations:[]})
  if(url.includes('/read?'))return Response.json({history:[]})
  if(url.endsWith('/confirm')&&reject){reject=false;plan={...plan,version:4};return Response.json({detail:{code:'baseline-conflict',message:'星图已更改，先重预览'}},{status:409})}
  if(url.endsWith('/preview')){plan=fixtures(body.expectedVersion+1,body.selected);return Response.json(plan)}
  throw Error('Unexpected request '+url)
 })
 const first=renderFlow({proposalId:plan.proposalId})
 fireEvent.click(await screen.findByRole('button',{name:'确认所选变更'}))
 expect((await screen.findByRole('alert')).textContent).toContain('星图已更改')
 expect(screen.queryByRole('region',{name:'前后星图对照'})).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'重新预览'}))
 await screen.findByText(/已用当前状态重新预览/)
 expect(journal.filter(req=>req.url.endsWith('/preview')).at(-1)?.body).toMatchObject({expectedVersion:4,selected:['upper','child','free']})
 expect(journal.filter(req=>req.url.endsWith('/confirm'))).toHaveLength(1)
 first.unmount()
 // After a real process restart, the server intentionally publishes only the
 // checkpoint summary and exact version, never an old evidence excerpt.
 plan={proposalId:'plan-c3',version:6,status:'paused',title:'结构批次',origin:'manual',scopeId:null,expiresAt:0,selected:['free']} as C3Proposal
 renderFlow({proposalId:plan.proposalId})
 expect(await screen.findByText(/保存的检查点/)).toBeTruthy()
 expect(screen.queryByRole('checkbox')).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'恢复并重新预览'}))
 await screen.findByRole('button',{name:'确认所选变更'})
 expect(journal.filter(req=>req.url.endsWith('/preview')).at(-1)?.body).toMatchObject({expectedVersion:6,selected:['free']})
})

test('pending relation evidence opens the exact cited original version; withdrawn and same-source rows are not represented as confirmed',async()=>{
 const relation:C3Relation={id:'relation-7',node:'a',target:'b',nodeTitle:'局部性',targetTitle:'缓存',kind:'应用',status:'pending',evidence:[
  {id:'proof-1',noteId:'proof-note',sourceVersion:'original',currentVersion:'relocated',sourceOffset:9,offset:43,length:5,excerpt:'实际原文段',withdrawn:true,valid:false,method:'original',independent:false,claim:'原结论',conditions:'原条件'},
  {id:'proof-2',noteId:'copy-note',sourceVersion:'copy',currentVersion:'copy',offset:21,length:5,valid:false,method:'derivative',independent:false,originIds:['proof-1'],claim:'同结论',conditions:'原条件'},
  {id:'proof-deleted',noteId:'gone',sourceVersion:'gone',currentVersion:null,offset:13,length:2,valid:false,method:'original',claim:'原件已清除'}
 ]}
 mockServer(({url})=>url.includes('/relations?')?Response.json({relations:[relation]}):url.includes('/proposals?')?Response.json({proposals:[]}):Response.json({history:[]}))
 const open=vi.fn();const {container}=renderFlow({relationId:relation.id,onOpenNote:open})
 expect(await screen.findByText(/原关系仍保留原有身份/)).toBeTruthy()
 expect(screen.getByText(/同源转引（不独立）/)).toBeTruthy()
 const proof=container.querySelector<HTMLElement>('[data-c3-evidence="proof-1"]')!
 fireEvent.click(within(proof).getByRole('button',{name:'打开原始笔记'}))
 expect(open).toHaveBeenCalledWith('proof-note',{version:'original',offset:9,length:5})
 expect(within(proof).queryByText('实际原文段')).toBeNull()
 expect(within(container.querySelector<HTMLElement>('[data-c3-evidence="proof-deleted"]')!).queryByRole('button',{name:/笔记/})).toBeNull()
})

test('manual compose retains explicitly selected endpoint through next search and submits exact Unicode evidence only as preview',async()=>{
 const version='c'.repeat(64), bodyText='😀前缀\n这里是独立结论和数据';let plan: C3Proposal|undefined
 const makeHit=(id:string,title:string)=>({noteId:id,title,source:`独立原文 ${id}`,kind:'personal',version})
 const notes=[makeHit('a','先修'),makeHit('b','后修'),makeHit('proof','核验原文')]
 const journal=mockServer(({url,body})=>{
  if(url.includes('/proposals?'))return Response.json({proposals:plan?[plan]:[]})
  if(url.includes('/relations?'))return Response.json({relations:[]})
  if(url.includes('/read?'))return Response.json({history:[]})
  if(url.endsWith('/library/search'))return Response.json({results:body.query?[notes[1],notes[2]]:[notes[0]],omitted:0})
  if(url.includes('/library/note/proof'))return Response.json({note:{id:'proof',body:bodyText,source:'实际来源',expected_version:version},resolvedId:'proof',references:[],attachments:[],versions:[],strict:false,agentReadable:true,shareEligible:false})
  if(url.endsWith('/changes/preview')){plan={...fixtures(),title:body.title,origin:'manual'};return Response.json(plan)}
  throw Error('Unexpected request '+url)
 })
 renderFlow()
 fireEvent.click(await screen.findByRole('button',{name:'起草关系变更'}))
 const origin=screen.getByRole('combobox',{name:'关系起点'}) as HTMLSelectElement
 await waitFor(()=>expect(origin.querySelector('option[value="a"]')).toBeTruthy())
 fireEvent.change(origin,{target:{value:'a'}})
 fireEvent.change(screen.getByRole('searchbox',{name:'笔记关键词'}),{target:{value:'后修'}})
 fireEvent.click(screen.getByRole('button',{name:'检索笔记'}))
 const target=screen.getByRole('combobox',{name:'关系终点'})
 await waitFor(()=>expect(target.querySelector('option[value="b"]')).toBeTruthy())
 expect(origin.value).toBe('a')
 fireEvent.change(target,{target:{value:'b'}})
 fireEvent.change(screen.getByRole('combobox',{name:'证据原笔记'}),{target:{value:'proof'}})
 const raw=await screen.findByRole('textbox',{name:'证据原文（选择片段）'}) as HTMLTextAreaElement
 raw.setSelectionRange('😀前缀\n'.length,'😀前缀\n这里是独立'.length)
 fireEvent.select(raw)
 for(const [name,value] of [['对应结论','确切结论'],['适用条件','同场同量'],['变更原因','复核来源']])fireEvent.change(screen.getByRole('textbox',{name}),{target:{value}})
 fireEvent.click(screen.getByRole('button',{name:'生成变更预览'}))
 await screen.findByText('预览已更新，尚未写入星图。')
 const sent=journal.filter(req=>req.url.endsWith('/changes/preview')).at(-1)?.body.operations
 expect(sent).toHaveLength(2)
 expect(sent[0].relation).toEqual({node:'a',target:'b',kind:'依赖'})
 expect(sent[1].evidence).toMatchObject({relationId:sent[0].id,sourceVersion:version,offset:4,length:5,claim:'确切结论',conditions:'同场同量',noteId:'proof'})
 expect(sent[1].evidence).not.toHaveProperty('excerpt')
 expect(journal.filter(req=>req.url.endsWith('/confirm'))).toHaveLength(0)
})

test('unproven notes-origin draft is a blocked candidate; edit re-previews same proposal ID without granting itself permission',async()=>{
 let plan:C3Proposal|undefined
 const journal=mockServer(({url,body})=>{
  if(url.includes('/proposals?'))return Response.json({proposals:plan?[plan]:[]})
  if(url.includes('/relations?'))return Response.json({relations:[]})
  if(url.includes('/read?'))return Response.json({history:[]})
  if(url.endsWith('/library/search'))return Response.json({results:[],omitted:0})
  if(url.endsWith('/changes/preview')){
   const op=body.operations[0];const item:C3Item={...op,group:'知识关系',allowed:false,issue:'缺少独立原始证据',before:null,after:{...op.relation,id:'candidate-edge',nodeTitle:'起点',targetTitle:'终点'}}
   plan={...fixtures((plan?.version??0)+1,[op.id]),origin:'manual',title:body.title,bodiesAfter:[],items:[item],blocking:['缺少独立原始证据']};return Response.json(plan)
  }
  throw Error('Unexpected request '+url)
 })
 renderFlow({initialDraft:{kind:'create',node:'n-1',target:'n-2',nodeTitle:'起点',targetTitle:'终点',relationKind:'应用'}})
 expect((await screen.findByRole('combobox',{name:'关系起点'}) as HTMLSelectElement).value).toBe('n-1')
 fireEvent.change(screen.getByRole('textbox',{name:'变更原因'}),{target:{value:'待补证'}})
 fireEvent.click(screen.getByRole('button',{name:'生成变更预览'}))
 expect((await screen.findByRole('button',{name:'确认所选变更'}) as HTMLButtonElement).disabled).toBe(true)
 fireEvent.click(screen.getByRole('button',{name:'编辑并补充依据'}))
 expect((screen.getByRole('combobox',{name:'关系终点'}) as HTMLSelectElement).value).toBe('n-2')
 fireEvent.change(screen.getByRole('textbox',{name:'变更原因'}),{target:{value:'保留待补证候选'}})
 fireEvent.click(screen.getByRole('button',{name:'生成变更预览'}))
 await screen.findByText(/第 2 版/)
 expect(journal.filter(req=>req.url.endsWith('/changes/preview')).at(-1)?.body).toMatchObject({proposalId:'plan-c3',expectedVersion:1})
 expect(journal.some(req=>req.url.endsWith('/confirm'))).toBe(false)
})

test('claim conditions remain separate and a withdrawn proof restores only its stable identity through actual preview',async()=>{
 const proof={id:'proof-original',relationId:'rel-stable',noteId:'note-a',sourceVersion:'a'.repeat(64),offset:4,length:2,claim:'条件甲结论',conditions:'条件甲',method:'original' as const,valid:false,independent:false,withdrawn:true}
 const relation:C3Relation={id:'rel-stable',node:'note-a',target:'note-b',nodeTitle:'A知识',targetTitle:'B知识',kind:'依赖',status:'pending',evidence:[proof],independentCount:1,claimStates:[
  {claim:'条件甲结论',conditions:'条件甲',required:true,supported:false,conflict:false},
  {claim:'条件乙结论',conditions:'条件乙',required:true,supported:true,conflict:false},
  {claim:'同源矛盾',conditions:'条件甲',required:false,supported:false,conflict:true,sourceConflict:true,independentConflict:false}
 ]}
 let plan:C3Proposal|undefined
 const calls=mockServer(({url,body})=>{
  if(url.includes('/relations?'))return Response.json({relations:[relation]})
  if(url.includes('/proposals?'))return Response.json({proposals:plan?[plan]:[]})
  if(url.includes('/read?'))return Response.json({history:[]})
  if(url.endsWith('/preview')){
   const requested=body.operations[0]
   plan={...fixtures(1,[requested.id]),title:'恢复原依据',items:[{id:requested.id,group:'原始依据',kind:'evidence',action:'restore',reason:'恢复同一原始依据',before:proof,after:{...proof,withdrawn:false,valid:true},allowed:true,dependsOn:[]}],bodiesBefore:[],bodiesAfter:[]}
   return Response.json(plan)
  }
  throw Error('unexpected '+url)
 })
 const {container}=renderFlow({relationId:relation.id})
 const claim=await screen.findByRole('region',{name:'按结论和适用条件核验'})
 expect(within(claim).getAllByText(/缺乏有效独立支持/)).toHaveLength(2)
 expect(claim.querySelectorAll('[data-d3-claim-supported="true"]')).toHaveLength(1)
 expect(within(claim).getByText(/同源记录内部不一致/)).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'预览恢复此依据'}))
 await screen.findByRole('button',{name:'确认所选变更'})
 const requested=calls.find(c=>c.url.endsWith('/preview'))!.body.operations[0]
 expect(requested).toMatchObject({kind:'evidence',action:'restore',evidence:{id:'proof-original',relationId:'rel-stable'}})
 expect(requested.evidence).toEqual({id:'proof-original',relationId:'rel-stable'})
 expect(calls.some(c=>c.url.endsWith('/confirm'))).toBe(false)
 expect(container.textContent).toContain('恢复依据')
})