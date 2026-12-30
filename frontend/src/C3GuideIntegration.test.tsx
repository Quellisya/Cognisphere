import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {Chat} from './Chat'
import {C3EvidenceReader,matchForEvidence} from './C3EvidenceReader'
import {C3RelationPolicy} from './C3RelationPolicy'
import type {Body} from './BodyEditor'
import type {GuideSettings} from './GuideClient'

const path='C:/c3-isolated',token='session'
const bodies:Body[]=[{id:'gal',name:'计算机系统',parent:'',kind:'星系',x:20,y:20,color:'#88ccff'}]
const profile:GuideSettings={mode:'local',model:'stub',endpoint:'http://127.0.0.1:11434/v1',address:'',configured:true,persistent:false,connection:'ok',nativeTools:'supported',revision:1}
const skill={id:'builtin:domain',name:'课程建域',version:1,builtin:true,instructions:'候选关系',capabilities:['inspect_scope','create_relation']}
const scope={id:'parent-task',label:'缓存关系',galaxyIds:['gal'],parentId:null,remainingCalls:8,remainingInputChars:20000,model:'stub',service:profile.endpoint}
const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}))
const change=(name:string,value:string)=>fireEvent.change(screen.getByLabelText(name,{exact:true}),{target:{value}})
afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear()})

test('the checked parent and actual skill can request a proposal only through the explicit entry; never submits from chat',async()=>{
 const requests:{url:string;method:string;body?:any}[]=[]
 let draft={revision:0,prompt:'比较缓存和局部性',suggestions:[]},granted=false,mismatch=false
 const open=vi.fn()
 vi.stubGlobal('fetch',vi.fn(async(url:string,init?:RequestInit)=>{
  const body=init?.body&&JSON.parse(String(init.body)),method=init?.method??'GET';requests.push({url,method,body})
  const route=new URL(url,'http://localhost').pathname
  if(route.endsWith('/guide/settings'))return Response.json(profile)
  if(route.endsWith('/guide/state'))return Response.json(draft)
  if(route.endsWith('/guide/draft')){draft={...draft,revision:draft.revision+1,prompt:body.prompt};return Response.json(draft)}
  if(route.endsWith('/guide/skills'))return Response.json({skills:[skill],capabilities:[{id:'create_relation',availableInC3:true}]})
  if(route.includes('/guide/skills/'))return Response.json(skill)
  if(route.endsWith('/library/policies'))return Response.json({revision:1,default:{read:'allow',send:'allow'},domains:[]})
  if(route.endsWith('/guide/scopes')||route.endsWith('/guide/scopes/'+scope.id))return Response.json({...scope,changeActions:granted?['relation']:[]})
  if(route.endsWith('/changes/scope-grant')){granted=body.allowed;return Response.json({scopeId:scope.id,active:granted,actions:granted?['relation']:[]})}
  if(route.endsWith('/guide/chat')){
   const tool=body.proposalMode?'propose_changes':'inspect_scope'
   const base={reply:body.proposalMode?'原生关系草案':'只读范围',skill:{id:skill.id,version:1},followup:true,
    toolReceipt:{tool,callId:'native-id',status:'preview-only',confirmationRequired:true,writesPerformed:0,skillId:skill.id,skillVersion:1,...(body.proposalMode?{proposalId:mismatch?'mismatched-id':'accepted-proposal',version:1}:{})}}
   return Response.json({...base,...(body.proposalMode?{proposal:{proposalId:'accepted-proposal',version:1,scopeId:scope.id,origin:'native'}}:{})})
  }
  if(route.endsWith('/api/usage'))return Response.json('')
  return Response.json([])
 }))
 render(<Chat path={path} token={token} bodies={bodies} locate={()=>{}} scopedGuide onOpenProposal={open}/>)
 await screen.findByText('本地兼容服务 · stub')
 click('工具与设置')
 fireEvent.click(screen.getByText('资料、权限与预算',{exact:true}))
 await screen.findByLabelText('任务名称')
 change('任务名称','缓存关系');fireEvent.click(screen.getByLabelText('计算机系统',{exact:true}));click('建立资料任务')
 await screen.findByTestId('v2r-guide-current-scope')
 fireEvent.click(screen.getByText('Skill 工作流',{exact:true}))
 fireEvent.click(await within(await screen.findByRole('group',{name:'可用 Skills'})).findByRole('button',{name:/课程建域/}))
 fireEvent.click(await screen.findByRole('button',{name:'在对话中 @Skill'}))
 const proposalButton=()=>screen.getByTestId('v2r-guide-propose-changes') as HTMLButtonElement
 expect(proposalButton().disabled).toBe(true)
 expect(requests.filter(r=>r.url.endsWith('/guide/chat')||r.url.endsWith('/changes/scope-grant'))).toHaveLength(0)
 fireEvent.click(screen.getByText('关系提案权限',{exact:true}))
 click('授权本任务生成关系提案')
 await screen.findByText('已授权当前任务生成候选')
 expect(requests.find(r=>r.url.endsWith('/changes/scope-grant'))?.body).toEqual({path,scopeId:scope.id,actions:['relation'],allowed:true})
 expect(proposalButton().disabled).toBe(false)
 click('发送')
 await screen.findByText(/只读工具回执：inspect_scope · native-id/)
 expect(requests.filter(r=>r.url.endsWith('/guide/chat'))[0].body.proposalMode).toBeUndefined()
 expect(open).not.toHaveBeenCalled()
 change('消息','明确生成缓存关联的提案。')
 click('工具与设置')
 click('在对话中 @Skill')
 click('生成关系变更提案')
 const review=await screen.findByTestId('v2r-guide-open-proposal')
 expect(requests.filter(r=>r.url.endsWith('/guide/chat'))[1].body).toMatchObject({path,scopeId:scope.id,skillId:skill.id,skillVersion:1,proposalMode:true,memories:[]})
 expect(requests.filter(r=>r.url.endsWith('/guide/chat'))[1].body.materialGrant).toBeUndefined()
 expect(open).not.toHaveBeenCalled();fireEvent.click(review);expect(open).toHaveBeenCalledWith('accepted-proposal')
 expect(requests.filter(r=>r.url.includes('/changes/')&&!r.url.endsWith('/scope-grant'))).toHaveLength(0)
 change('消息','核验不一致的候选回执。')
 click('工具与设置')
 click('在对话中 @Skill');mismatch=true
 click('生成关系变更提案')
 await screen.findByText('未取得同一任务的完整原生候选回执，草稿保留。')
 expect(screen.getAllByTestId('v2r-guide-open-proposal')).toHaveLength(1)
 expect((screen.getByLabelText('消息') as HTMLTextAreaElement).value).toContain('核验不一致的候选回执')
 click('撤销本任务提案权限')
 await screen.findByText('当前任务未获候选提案权限')
 expect(proposalButton().disabled).toBe(true)
 expect(requests.filter(r=>r.url.endsWith('/changes/scope-grant')).at(-1)?.body.allowed).toBe(false)
})

test('evidence opens only the original note and exact historical version, and aligns Unicode without write calls',async()=>{
 const noteId='signed-original'
 const original={id:noteId,body:'# 😀 cache\n独立缓存证据',source:'实际记载',expected_version:'version-one'}
 const current={...original,expected_version:'version-two',body:'# 最新笔记，不是证据'}
 const excerpt='独立缓存证据',offset=Array.from('# 😀 cache\n').length
 const source={version:original.expected_version,offset,length:Array.from(excerpt).length,excerpt}
 const calls:{pathname:string,method:string}[]=[]
 vi.stubGlobal('fetch',vi.fn(async(url:string,init?:RequestInit)=>{
  const pathname=new URL(url,'http://localhost').pathname;calls.push({pathname,method:init?.method??'GET'})
  if(pathname.endsWith('/version/version-one'))return Response.json(original)
  return Response.json({note:current,resolvedId:noteId,references:[],attachments:[],versions:[],galaxyIds:[],planetIds:[],strict:true,agentReadable:false,shareEligible:false})
 }))
 expect(matchForEvidence(source,original)).toEqual({offset,length:source.length})
 expect(matchForEvidence({...source,excerpt:'错误片段'},original)).toBeUndefined()
 expect(matchForEvidence(source,current)).toBeUndefined()
 render(<C3EvidenceReader path={path} noteId={noteId} source={source}/>)
 const region=screen.getByTestId('v2r-c3-evidence-reader')
 expect((await within(region).findByTestId('v2r-reader-raw')).querySelector('mark')?.textContent).toBe(excerpt)
 expect(within(region).getByText(/证据引用的历史原文/)).toBeTruthy()
 expect(within(region).queryByText(/最新笔记，不是证据/)).toBeNull()
 expect(calls).toEqual([{pathname:'/api/v2/library/note/'+noteId,method:'GET'},{pathname:'/api/v2/library/note/'+noteId+'/version/version-one',method:'GET'}])
})

test('unreadable original history never substitutes new text for old evidence',async()=>{
 const noteId='signed-original',current={id:noteId,expected_version:'v2',body:'现在的笔记，不是证据',source:'当前'}
 vi.stubGlobal('fetch',vi.fn(async(url:string)=>url.includes('/version/')?Response.json({detail:'missing'},{status:404}):
  Response.json({note:current,resolvedId:noteId,references:[],attachments:[],versions:[],galaxyIds:[],planetIds:[],strict:true,agentReadable:false,shareEligible:false})))
 render(<C3EvidenceReader path={path} noteId={noteId} source={{version:'v1',offset:0,length:3}}/>)
 expect((await screen.findByRole('alert')).textContent).toContain('没有用当前笔记替换原始依据')
 expect(screen.queryByText('现在的笔记，不是证据')).toBeNull()
})

test('global and domain relationship policy uses explicit CAS, separate from source sharing',async()=>{
 let policy={revision:12,default:'allow',domains:[{id:'gal',name:'计算机系统',write:'allow',overridden:false}]}
 const calls:any[]=[],changed=vi.fn()
 vi.stubGlobal('fetch',vi.fn(async(url:string,init?:RequestInit)=>{
  calls.push({url,method:init?.method??'GET',body:init?.body&&JSON.parse(String(init.body))})
  if(init?.method==='PUT')policy={...policy,revision:13,domains:[{...policy.domains[0],write:'deny',overridden:true}]}
  return Response.json(policy)
 }))
 render(<C3RelationPolicy path={path} token={token} initialBodyId="gal" onChanged={changed}/>)
 expect(calls).toHaveLength(0)
 fireEvent.click(screen.getByText('关系与结构权限',{exact:true}))
 await screen.findByLabelText('结构权限范围')
 expect((screen.getByLabelText('结构权限范围') as HTMLSelectElement).value).toBe('gal')
 change('关系变更审批权限','deny')
 expect(calls.filter(c=>c.method==='PUT')).toHaveLength(0)
 click('保存关系权限')
 await waitFor(()=>expect(changed).toHaveBeenCalledTimes(1))
 expect(calls.find(c=>c.method==='PUT')).toEqual({url:'/api/v2/changes/policy',method:'PUT',body:{path,galaxyId:'gal',write:'deny',expectedRevision:12}})
})
