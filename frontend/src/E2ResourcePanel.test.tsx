import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {E2ResourcePanel} from './E2ResourcePanel'
import {
 publicE2Href,verifyE2Resource,type E2Check,type E2Prerequisite,type E2Recommendations,type E2Resource
} from './E2ResourceClient'

const props={path:'scoped-workspace',token:'scoped-session',workspaceId:'workspace-actual',knowledgeId:'knowledge-cache',
 noteId:'note-cache',goalId:'goal-exam'}
const profile='active-profile-4'
const emptyCheck:E2Check={status:'unchecked',checkedAt:null,reason:null,httpStatus:null}
const verified:E2Check={status:'reachable',checkedAt:'2026-05-04T10:31:00Z',reason:null,httpStatus:204}
const item:E2Resource={id:'catalog-cache',kind:'catalog',provider:'CMU',site:'cs.cmu.edu',title:'缓存复习资源',
 chapter:'Cache Lab · Part B',url:'https://csapp.cs.cmu.edu/3e/labs.html',language:'en',fee:'free',difficulty:'intermediate',
 prerequisite:{label:'地址与数组',state:'gap'},reason:'期末复习的缓存应用缺口',linkCheck:emptyCheck,saved:false,revision:0,feedback:null}
const localFile:E2Resource={id:'file-actual',kind:'private-file',provider:'本机',title:'我的本地资料',linkCheck:emptyCheck,saved:true,revision:0,feedback:null}
const prior:E2Prerequisite={knowledgeId:'knowledge-array',noteId:'note-array',title:'数组与地址',state:'gap',taskId:'task-array',criterionIndex:2,
 actions:{continue:true,definition:true,resources:true,verify:true}}
const gap={conditionId:'condition-cache',label:'缓存局部性应用',knowledgeId:props.knowledgeId,taskId:'task-cache',criterionIndex:0,status:'pending'}
function response(knowledgeId=props.knowledgeId,patch:Partial<E2Recommendations>={}):E2Recommendations{
 const selected=knowledgeId===props.knowledgeId
 return {workspaceId:props.workspaceId,profileInstanceId:profile,context:{knowledgeId,noteId:selected?props.noteId:prior.noteId,
  goalId:selected?props.goalId:null,title:selected?'缓存局部性':'数组与地址',purposes:selected?['exam']:[],gaps:selected?[gap]:[],prerequisites:selected?[prior]:[]},
  items:selected?[item]:[],saved:selected?[localFile]:[],...patch}
}
type RequestRecord={endpoint:string;body:Record<string,unknown>;session:string|null}
const prefix='/api/v2/learning/resources/'
function fixture(resolve:(call:RequestRecord)=>Response|Promise<Response>){
 const calls:RequestRecord[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:RequestInfo|URL,init?:RequestInit)=>{
  const url=String(input),body=JSON.parse(String(init?.body??'{}'))
  expect(url.startsWith(prefix)).toBe(true)
  expect(init?.method).toBe('POST')
  const call={endpoint:url.slice(prefix.length),body,session:new Headers(init?.headers).get('X-Session')}
  calls.push(call)
  return resolve(call)
 }))
 return calls
}
function scope(call:RequestRecord){return {workspaceId:props.workspaceId,profileInstanceId:profile,knowledgeId:call.body.knowledgeId}}
function openDetails(root:HTMLDetailsElement,open=true){root.open=open;fireEvent(root,new Event('toggle'))}
function panel(){return screen.getByTestId('e2-resource-panel') as HTMLDetailsElement}
async function begin(){openDetails(panel());await screen.findByRole('heading',{name:item.title})}
function card(title:string){const article=screen.getByRole('heading',{name:title}).closest('article');expect(article).not.toBeNull();return within(article!)}
afterEach(()=>{cleanup();vi.unstubAllGlobals()})

test('closed E2 disclosure has no requests; genuine context and filters are sent without note content',async()=>{
 const calls=fixture(call=>Response.json(response(props.knowledgeId,call.body.filters?{items:[]}:{})))
 render(<E2ResourcePanel {...props} profileInstanceId={profile}/>)
 expect(calls).toEqual([])
 await begin()
 expect(calls).toEqual([{endpoint:'recommend',body:{path:props.path,knowledgeId:props.knowledgeId,goalId:props.goalId,expectedProfileInstanceId:profile},session:props.token}])
 expect(screen.getByText(/Cache Lab · Part B/)).toBeTruthy()
 expect(screen.getByText(/期末复习的缓存应用缺口/)).toBeTruthy()
 expect(screen.getByText(/学习目的：考试/)).toBeTruthy()
 expect(card(item.title).getByRole('link',{name:'在外部打开'}).getAttribute('rel')).toBe('noopener noreferrer')
 fireEvent.change(screen.getByLabelText('语言'),{target:{value:'zh'}})
 await screen.findByText(/没有匹配当前目标和筛选条件/)
 expect(calls.at(-1)?.body.filters).toEqual({language:'zh'})
 fireEvent.change(screen.getByLabelText('费用'),{target:{value:'free'}})
 await waitFor(()=>expect(calls.at(-1)?.body.filters).toEqual({language:'zh',fee:'free'}))
 fireEvent.change(screen.getByLabelText('难度'),{target:{value:'intermediate'}})
 await waitFor(()=>expect(calls.at(-1)?.body.filters).toEqual({language:'zh',fee:'free',difficulty:'intermediate'}))
 fireEvent.change(screen.getByLabelText('前置要求'),{target:{value:'gap'}})
 await waitFor(()=>expect(calls.at(-1)?.body.filters).toEqual({language:'zh',fee:'free',difficulty:'intermediate',prerequisite:'gap'}))
 fireEvent.click(screen.getByRole('button',{name:'重置筛选'}))
 await screen.findByRole('heading',{name:item.title})
 expect(calls.every(c=>c.endpoint==='recommend'&&!('noteId'in c.body)&&!('content'in c.body))).toBe(true)
})

test('link verification is explicit with real time and no auto retry or false current success',async()=>{
 let checks=0
 const calls=fixture(call=>call.endpoint==='verify'?(++checks===1?Response.json({...scope(call),resourceId:item.id,linkCheck:verified}):new Response('',{status:409})):Response.json(response()))
 render(<E2ResourcePanel {...props}/>)
 await begin()
 expect(card(item.title).getByText(/尚未核验链接/)).toBeTruthy()
 expect(calls.map(c=>c.endpoint)).toEqual(['recommend'])
 fireEvent.click(card(item.title).getByRole('button',{name:'核验链接'}))
 await waitFor(()=>expect(card(item.title).getByText(/上次检查时可访问/)).toBeTruthy())
 expect(screen.getByTestId('e2-resource-panel').querySelector('time')?.dateTime).toBe(verified.checkedAt)
 expect(calls.at(-1)?.body).toEqual({path:props.path,knowledgeId:props.knowledgeId,resourceId:item.id,expectedProfileInstanceId:profile})
 fireEvent.click(card(item.title).getByRole('button',{name:'核验链接'}))
 await screen.findByRole('alert')
 expect(card(item.title).getByText(/未能核验链接/)).toBeTruthy()
 expect(screen.getByTestId('e2-resource-panel').querySelector('time')).toBeNull()
 expect(calls.map(c=>c.endpoint)).toEqual(['recommend','verify','verify'])
})

test('explicit save, feedback, remove and private link use live scope and authority revisions',async()=>{
 const privateLink:E2Resource={...item,id:'owned-reading',kind:'private-link',title:'用户参考资料',provider:'私人',saved:true,revision:1}
 const calls=fixture(call=>{
  if(call.endpoint==='recommend')return Response.json(response())
  const resource=call.body.privateLink?privateLink:{...item,saved:call.endpoint!=='remove',revision:call.endpoint==='save'?1:call.endpoint==='feedback'?2:3,
   feedback:call.endpoint==='feedback'?'consulted':null}
  return Response.json({...scope(call),resource})
 })
 render(<E2ResourcePanel {...props}/>)
 await begin()
 fireEvent.click(card(item.title).getByRole('button',{name:'关联到此知识点'}))
 await screen.findByText('已关联到此知识点。')
 expect(calls.at(-1)?.body).toEqual({path:props.path,knowledgeId:props.knowledgeId,resourceId:item.id,expectedRevision:0,expectedProfileInstanceId:profile})
 fireEvent.change(card(item.title).getByLabelText('资料反馈'),{target:{value:'consulted'}})
 expect(calls.at(-1)?.endpoint).toBe('save')
 fireEvent.click(card(item.title).getByRole('button',{name:'保存资料反馈'}))
 await screen.findByText('已记录资料反馈。')
 expect(calls.at(-1)?.body.expectedRevision).toBe(1)
 expect(calls.at(-1)?.body.feedback).toBe('consulted')
 fireEvent.click(card(item.title).getByRole('button',{name:'解除资料关联'}))
 await screen.findByText('已解除资料关联。')
 expect(calls.at(-1)?.body.expectedRevision).toBe(2)
 const privateDetails=screen.getByText('关联私人链接').closest('details')!
 openDetails(privateDetails)
 fireEvent.change(screen.getByLabelText('私人资料名称'),{target:{value:privateLink.title}})
 fireEvent.change(screen.getByLabelText('私人资料链接'),{target:{value:'https://example.org/user-reading'}})
 fireEvent.click(screen.getByRole('button',{name:'保存并关联私人链接'}))
 await screen.findByRole('heading',{name:privateLink.title})
 expect(calls.at(-1)?.body).toEqual({path:props.path,knowledgeId:props.knowledgeId,privateLink:{title:privateLink.title,url:'https://example.org/user-reading'},expectedRevision:0,expectedProfileInstanceId:profile})
 expect(card(localFile.title).queryByRole('button',{name:'解除资料关联'})).toBeNull()
})

test('all prerequisite choices use real stable knowledge, note and task identity',async()=>{
 const calls=fixture(call=>Response.json(response(String(call.body.knowledgeId))))
 const onReadNote=vi.fn(),onOpenAssessment=vi.fn()
 render(<E2ResourcePanel {...props} onReadNote={onReadNote} onOpenAssessment={onOpenAssessment}/>)
 await begin()
 fireEvent.click(screen.getByRole('button',{name:'查定义 / 原始来源'}))
 expect(onReadNote).toHaveBeenCalledWith(prior.noteId,prior.knowledgeId)
 fireEvent.click(screen.getByRole('button',{name:'前往前置核验'}))
 expect(onOpenAssessment).toHaveBeenCalledWith({knowledgeId:prior.knowledgeId,taskId:prior.taskId,criterionIndex:prior.criterionIndex})
 fireEvent.click(screen.getByRole('button',{name:'查看核验证据'}))
 expect(onOpenAssessment).toHaveBeenCalledWith({knowledgeId:props.knowledgeId,taskId:gap.taskId,criterionIndex:gap.criterionIndex})
 fireEvent.click(screen.getByRole('button',{name:'找前置资料'}))
 await screen.findByText('数组与地址',{selector:'.e2-target strong'})
 expect(calls.at(-1)?.body).toEqual({path:props.path,knowledgeId:prior.knowledgeId})
 fireEvent.click(screen.getByRole('button',{name:'返回当前知识的资源'}))
 await screen.findByRole('heading',{name:item.title})
 fireEvent.click(screen.getByRole('button',{name:'继续当前评估'}))
 expect(panel().open).toBe(false)
 expect(calls.every(c=>c.endpoint==='recommend')).toBe(true)
})

test('scope mismatch suppresses recommendations, and unsafe URLs cannot be opened or sent',async()=>{
 fixture(()=>Response.json(response(props.knowledgeId,{workspaceId:'not-current'})))
 render(<E2ResourcePanel {...props}/>)
 openDetails(panel())
 expect(await screen.findByRole('alert')).toBeTruthy()
 expect(screen.queryByRole('heading',{name:item.title})).toBeNull()
 expect(publicE2Href('https://alice:secret@example.com/')).toBeUndefined()
 expect(publicE2Href('http://127.0.0.1:8190/')).toBeUndefined()
 expect(publicE2Href('javascript:alert(1)')).toBeUndefined()
 expect(publicE2Href('http://169.254.169.254/')).toBeUndefined()
 expect(publicE2Href('https://docs.python.org/3/tutorial/')).toBe('https://docs.python.org/3/tutorial/')
})
test('scoped mutation pins a legitimate legacy null profile and rejects stale or wrong receipts',async()=>{
 const calls=fixture(call=>Response.json({...scope(call),profileInstanceId:null,resourceId:'different-resource',linkCheck:verified}))
 await expect(verifyE2Resource({...props,profileInstanceId:null},item.id)).rejects.toMatchObject({status:502})
 expect(calls[0].body.expectedProfileInstanceId).toBeNull()
})
