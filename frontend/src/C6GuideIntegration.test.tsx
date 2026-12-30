import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import {Chat} from './Chat'
import {App,type Session} from './App'
import type {GuideSettings} from './GuideClient'
import type {C6Conversation} from './C6MemoryClient'
import type {C6DraftState} from './C6GuideDraft'
const path='C:/c6-fixture'
const local:GuideSettings={mode:'local',model:'fixture',endpoint:'http://127.0.0.1:11434/v1',address:'https://fixture.invalid/v1',configured:true,persistent:true,revision:1,connection:'ok',nativeTools:'supported'}
const person={name:'微光',style:'简洁',retentionDays:30,revision:1}
const task={id:'proposal-stable',kind:'approval',status:'paused',version:2,label:'待审关系',candidateCount:1}
const seen=vi.hoisted(()=>({imports:0}))
vi.mock('./V2RUniverseScene',()=>{seen.imports++;return {default:({onClose,onOpenReaderGuide}:{onClose:()=>void;onOpenReaderGuide?:()=>void})=><section data-testid="c6-real-viewer-stub"><button onClick={onClose}>返回工作台</button><button onClick={onOpenReaderGuide}>专注阅读向导</button></section>}})
afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear()})
function server(){
 const conversations=new Map<string,C6Conversation>(),drafts=new Map<string,C6DraftState>(),turns=new Map<string,{id:string;prompt:string;reply:string;at:number;kind:string}[]>()
 const posts:{url:string;body:any}[]=[],draftWrites:{url:string;body:any}[]=[],spent=new Set<string>()
 let count=0
 function initial(c:C6Conversation){return {conversationId:c.id,recording:c.recording,conversationVersion:c.version!,revision:0,prompt:'',editId:null}}
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const url=new URL(input,'http://local'),body=init?.body&&JSON.parse(String(init.body))
  if(init?.method&&init.method!=='GET')posts.push({url:url.pathname,body})
  const match=url.pathname.match(/^\/api\/v2\/journal\/conversations\/([^/]+)(\/draft)?$/)
  if(match){
   const c=conversations.get(match[1]);if(!c)return new Response(null,{status:404})
   if(match[2]){
    const row=drafts.get(c.id)??initial(c)
    if(init?.method==='PUT'){
     draftWrites.push({url:url.pathname,body})
     if(c.recording==='exclude'||body.conversationVersion!==c.version||body.expectedRevision!==row.revision||spent.has(body.editId))return Response.json({detail:'版本冲突或排除'},{status:409})
     const v={...row,prompt:body.prompt,editId:body.editId,revision:row.revision+1};drafts.set(c.id,v);return Response.json(v)
    }
    return Response.json(row)
   }
   if(init?.method==='PUT'){
    c.recording=body.recording;c.version=Number(c.version)+1;drafts.set(c.id,initial(c));return Response.json(c)
   }
   return Response.json({conversation:c,turns:turns.get(c.id)??[],summary:[],index:[]})
  }
  switch(url.pathname){
   case '/api/v2/guide/settings':return Response.json(local)
   case '/api/v2/guide/state':return Response.json({revision:1,prompt:'',suggestions:[]})
   case '/api/v2/guide/draft':throw Error('legacy workspace draft must not receive C6 input')
   case '/api/v2/journal/drafts/activate':return Response.json({active:true,legacyAvailable:false})
   case '/api/v2/guide/chat':{
    if(body.prompt.includes('FAIL_EXCLUDED'))return new Response(null,{status:504})
    const c=conversations.get(body.conversationId);let draftState:C6DraftState|undefined
    if(c?.recording==='allow'){
     const list=turns.get(c.id)??[];list.push({id:'t-'+list.length,prompt:body.prompt,reply:'真实模型回复',at:1,kind:'chat'});turns.set(c.id,list);c.turnCount=list.length
     const row=drafts.get(c.id)??initial(c);draftState={...row,revision:row.revision+1,...(row.editId===body.draftEditId?{prompt:'',editId:null}:{})};drafts.set(c.id,draftState)
     if(body.draftEditId)spent.add(body.draftEditId)
    }
    return Response.json({reply:'真实模型回复',...(draftState?{draftState}:{})})
   }
   case '/api/v2/journal/settings':return Response.json(person)
   case '/api/v2/journal/tasks':return Response.json([task])
   case '/api/v2/journal/conversations':
    if(init?.method==='POST'){const c:C6Conversation={id:'conv-'+(++count),createdAt:1,updatedAt:1,turnCount:0,title:body.title,recording:body.recording,version:1};conversations.set(c.id,c);drafts.set(c.id,initial(c));return Response.json(c)}
    return Response.json([...conversations.values()])
   case '/api/v2/journal/recall':return Response.json({query:body.query,found:true,memories:[{id:'m1',kind:'goal',text:'已确认复习 CSAPP',version:1}],turns:[],confirmedGoals:[],pendingSuggestions:[]})
   case '/api/v2/journal/memory-grant-preview':return Response.json({purpose:body.purpose,previewToken:'p1',items:[{id:'m1',kind:'goal',text:'已确认复习 CSAPP'}],model:'fixture',service:'local'})
   case '/api/v2/journal/memory-grant-confirm':return Response.json({grantToken:'g1'})
   case '/api/v1/notes':case '/api/v2/guide/materials':case '/api/v1/goals':case '/api/v1/analogies':return Response.json([])
   case '/api/v1/structure':return Response.json({aliases:{},links:[],revision:0,history:[]})
   case '/api/usage':return Response.json('')
   case '/api/v2/guide/skills':return Response.json({skills:[],capabilities:[]})
  }
  return new Response(null,{status:404})
 }))
 return {posts,drafts,draftWrites,conversations,turns}
}
const field=()=>screen.getByRole('textbox',{name:'消息'}) as HTMLTextAreaElement
const send=()=>screen.getByRole('button',{name:'发送'}) as HTMLButtonElement
function openTools(){
 const toggle=screen.getByRole('button',{name:'工具与设置'})
 if(toggle.getAttribute('aria-expanded')==='false')fireEvent.click(toggle)
}
async function enabled(){await vi.waitFor(()=>expect(field().disabled).toBe(false))}
async function openNew(recording:'allow'|'exclude'){
 openTools()
 const details=screen.getByTestId('v2r-c6-conversation') as HTMLDetailsElement
 if(!details.open)fireEvent.click(screen.getByText('会话与本地回忆'))
 fireEvent.click(await screen.findByRole('button',{name:recording==='allow'?'新建并允许记录':'新建排除会话'}))
 await vi.waitFor(()=>expect(screen.getByTestId('v2r-c6-active-conversation').getAttribute('data-recording')).toBe(recording));await enabled()
}
const chat=()=> <Chat token="test" path={path} scopedGuide locate={()=>{}} persona={person}/>
test('recorded conversation has independent CAS draft, explicit one-shot memory, and opaque selection reopens it without resending history',async()=>{
 const {posts,drafts}=server()
 localStorage.setItem('assistant-preferences:'+JSON.stringify(path),JSON.stringify({memories:['PRIVATE_OLD_BROWSER'],style:'详细'}))
 const first=render(chat())
 await screen.findByText('本地兼容服务 · fixture');expect(field().value).toBe('')
 fireEvent.change(field(),{target:{value:'temporary secret unsent'}})
 await new Promise(r=>setTimeout(r,300));expect(posts.some(p=>p.url.endsWith('/draft'))).toBe(false)
 await openNew('allow');expect(field().value).toBe('')
 fireEvent.change(field(),{target:{value:'正常记录草稿'}})
 await vi.waitFor(()=>expect(drafts.get('conv-1')?.prompt).toBe('正常记录草稿'))
 fireEvent.change(screen.getByLabelText('本地回忆查询'),{target:{value:'学习目标'}});fireEvent.click(screen.getByTestId('v2r-c6-recall'))
 await screen.findByText('已确认复习 CSAPP');expect(posts.filter(p=>p.url.endsWith('/guide/chat'))).toHaveLength(0)
 fireEvent.click(screen.getByLabelText('本次选择（仍需预览授权）'))
 fireEvent.click(screen.getByRole('button',{name:'预览本次记忆外发'}));await screen.findByTestId('v2r-c6-memory-grant-preview')
 fireEvent.click(screen.getByRole('button',{name:'确认本次记忆授权'}));await screen.findByTestId('v2r-c6-memory-grant')
 await vi.waitFor(()=>expect(send().disabled).toBe(false));fireEvent.click(send());await screen.findByText('真实模型回复')
 const sent=posts.find(p=>p.url.endsWith('/guide/chat'))?.body
 expect(sent).toMatchObject({path,prompt:'正常记录草稿',language:'',style:'',memories:[],conversationId:'conv-1',conversationVersion:1,memoryGrant:'g1'});expect(typeof sent.draftEditId).toBe('string');expect(drafts.get('conv-1')?.prompt).toBe('')
 expect(JSON.stringify(posts)).not.toContain('PRIVATE_OLD_BROWSER');expect(JSON.stringify(posts)).not.toContain('temporary secret unsent')
 await enabled();fireEvent.change(field(),{target:{value:'仍未提交的恢复草稿'}})
 await vi.waitFor(()=>expect(drafts.get('conv-1')?.prompt).toBe('仍未提交的恢复草稿'))
 first.unmount();render(chat());await screen.findByText('本地兼容服务 · fixture')
 await vi.waitFor(()=>expect(field().value).toBe('仍未提交的恢复草稿'));await screen.findByText('真实模型回复')
 expect(posts.filter(p=>p.url.endsWith('/guide/chat'))).toHaveLength(1)
 expect(Object.values(localStorage).some(v=>typeof v==='string'&&v.includes('仍未提交的恢复草稿'))).toBe(false)
 fireEvent.change(field(),{target:{value:'上次定了什么学习目标'}});fireEvent.click(send())
 await screen.findByText(/已确认的学习目标：已确认复习 CSAPP/);expect(posts.filter(p=>p.url.endsWith('/guide/chat'))).toHaveLength(1)
})
test('R06 excluded draft never hits persistence before/after failure or rapid switch; normal draft does not absorb excluded marker',async()=>{
 const {posts,drafts,draftWrites,turns}=server()
 const first=render(chat());await screen.findByText('本地兼容服务 · fixture')
 await openNew('allow');fireEvent.change(field(),{target:{value:'NORMAL_INDEPENDENT_DRAFT'}})
 await vi.waitFor(()=>expect(drafts.get('conv-1')?.prompt).toBe('NORMAL_INDEPENDENT_DRAFT'))
 await openNew('exclude');expect(field().value).toBe('')
 fireEvent.change(field(),{target:{value:'FAIL_EXCLUDED_SECRET'}});fireEvent.blur(field())
 await new Promise(r=>setTimeout(r,350));expect(draftWrites.some(p=>JSON.stringify(p).includes('FAIL_EXCLUDED_SECRET'))).toBe(false)
 fireEvent.click(send());await screen.findByText(/超时/);expect(field().value).toBe('FAIL_EXCLUDED_SECRET')
 fireEvent.change(field(),{target:{value:'SUCCESS_EXCLUDED_SECRET'}});fireEvent.click(send());await screen.findByText('真实模型回复')
 await vi.waitFor(()=>expect(field().value).toBe(''))
 fireEvent.change(field(),{target:{value:'EXCLUDED_NEXT_UNSENT'}});fireEvent.blur(field())
 openTools()
 fireEvent.change(screen.getByLabelText('选择已有会话'),{target:{value:'conv-1'}})
 await vi.waitFor(()=>expect(field().value).toBe('NORMAL_INDEPENDENT_DRAFT'))
 await new Promise(r=>setTimeout(r,350))
 expect(draftWrites.some(p=>JSON.stringify(p).includes('EXCLUDED_'))).toBe(false)
 expect(posts.some(p=>p.url==='/api/v2/guide/draft')).toBe(false)
 expect(turns.get('conv-2')??[]).toEqual([])
 expect(drafts.get('conv-1')?.prompt).toBe('NORMAL_INDEPENDENT_DRAFT')
 first.unmount();render(chat());await vi.waitFor(()=>expect(field().value).toBe('NORMAL_INDEPENDENT_DRAFT'))
 expect(Object.values(localStorage).some(v=>typeof v==='string'&&v.includes('EXCLUDED_'))).toBe(false)
})
test('same guide drawer from core and scene keeps actual draft, persona, task directory, and Escape returns original viewer',async()=>{
 server()
 const session:Session={token:'test',workspace:{path,name:'fixture'},bodies:[]}
 render(<App session={session}/>)
 fireEvent.click(screen.getByRole('button',{name:'AI 向导'}))
 const input=await screen.findByRole('textbox',{name:'消息'});await enabled()
 fireEvent.change(input,{target:{value:'未提交草稿'}})
 openTools()
 fireEvent.click(screen.getByTestId('v2r-c6-open-tasks'));await screen.findByTestId('v2r-c6-journal-drawer')
 fireEvent.click(screen.getByRole('button',{name:'返回向导'}));expect((input as HTMLTextAreaElement).value).toBe('未提交草稿')
 expect(seen.imports).toBe(0)
 const solid=screen.getByRole('button',{name:'实体向导'}) as HTMLButtonElement
 expect(solid.disabled).toBe(true)
 const entry=screen.getByRole('button',{name:'进入三维探索'})
 expect(document.getElementById(solid.getAttribute('aria-describedby')!)?.textContent).toContain('再打开场景向导选择实体')
 fireEvent.focus(entry);fireEvent.click(entry);await screen.findByTestId('c6-real-viewer-stub')
 expect(screen.queryByRole('textbox',{name:'消息'})).toBeNull()
 fireEvent.click(screen.getByTestId('v2r-c6-guide-scene'));expect(field()).toBe(input);expect(field().value).toBe('未提交草稿')
 expect((screen.getByRole('button',{name:'实体向导'}) as HTMLButtonElement).disabled).toBe(false)
 expect(screen.queryByRole('button',{name:'进入三维探索'})).toBeNull()
 fireEvent.keyDown(window,{key:'Escape'});await vi.waitFor(()=>expect(screen.getByTestId('c6-real-viewer-stub')).toBeTruthy())
 expect(screen.queryByRole('textbox',{name:'消息'})).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'专注阅读向导'}));expect(field()).toBe(input)
 expect((screen.getByRole('button',{name:'实体向导'}) as HTMLButtonElement).disabled).toBe(true)
 expect(screen.getByText(/实体向导仅在个人宇宙的三维星图向导中可用/)).toBeTruthy()
 expect(screen.queryByRole('button',{name:'进入三维探索'})).toBeNull()
 fireEvent.keyDown(window,{key:'Escape'});expect(screen.getByTestId('c6-real-viewer-stub')).toBeTruthy()
})
