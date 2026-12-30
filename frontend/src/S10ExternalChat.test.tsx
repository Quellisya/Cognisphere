import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import {Chat} from './Chat'
import type {Body} from './BodyEditor'
import type {GuideSettings} from './GuideClient'

const profile:GuideSettings={mode:'skip',model:'',endpoint:'http://127.0.0.1:11434/v1',address:'',configured:false,persistent:true,connection:'untested',nativeTools:'untested',revision:1}
const galaxy:Body={id:'g1',name:'合成星系',kind:'星系',parent:'',x:0,y:0,color:'#fff'}
const archived:Body={...galaxy,id:'g2',name:'归档星系',archived:true}
afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear()})
function fixture(accept:boolean){
 const starts:Record<string,unknown>[]=[],paths:string[]=[]
 const grant={id:'grant-cli',scopeId:'scope-cli',purpose:'task',transport:'codex-cli',model:'fixture',allowPaid:true,state:'active',version:1,expiresAt:Date.now()/1000+600,remaining:{calls:1,inputChars:50000,outputTokens:4096,feeCents:null}}
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const route=new URL(input,'http://localhost').pathname
  paths.push(route)
  if(route.endsWith('/guide/settings'))return Response.json(profile)
  if(route.endsWith('/journal/drafts/activate'))return Response.json({active:true,legacyAvailable:false})
  if(route.endsWith('/guide/skills'))return Response.json({skills:[],capabilities:[]})
  if(route.endsWith('/api/usage'))return Response.json('')
  if(route.endsWith('/agent/cli/ready'))return Response.json([{provider:'codex',status:'probe_passed',enabled:false,canStart:true,actualMcp:null,models:['fixture']},{provider:'claude',status:'isolation_required',enabled:false,canStart:false,actualMcp:null}])
  if(route.endsWith('/agent/cli/discover'))return Response.json(['codex','claude'].map(provider=>({provider,installed:false,kind:'missing',trusted:false,installId:null,path:null,version:null,status:'missing',actualMcp:null,canStart:false,selected:false})))
  if(route.endsWith('/agent/cli/authorize'))return Response.json({scopeId:'scope-cli',grantId:'grant-cli',grantRevision:1,scope:{id:'scope-cli',galaxyIds:['g1'],noteIds:[],transport:'codex-cli',model:'fixture',parentId:null,active:true},grant,usageUnknown:true})
  if(route.endsWith('/agent/cli/start')){starts.push(JSON.parse(String(init?.body)));return accept?Response.json({taskId:'task-cli',grantRevision:2,usageUnknown:true,status:'queued'}):Response.json({detail:'synthetic failure'},{status:409})}
  if(route.endsWith('/agent/cli/task-cli/status'))return Response.json({taskId:'task-cli',requestId:starts[0].requestId,provider:'codex',model:'fixture',grantRevision:2,type:'completed',status:'completed',cursor:1,elapsedMs:150,receipts:[],launchesLeft:0,toolsLeft:4})
  return Response.json([])
 }))
 return {starts,paths}
}
async function open(){
 render(<Chat path="C:/fixture" token="t" workspaceIdentity="p1" scopedGuide locate={()=>{}} bodies={[galaxy,archived]}/>)
 const input=screen.getByRole<HTMLTextAreaElement>('textbox',{name:'消息'})
 await waitFor(()=>expect(input.disabled).toBe(false))
 const send=screen.getByRole<HTMLButtonElement>('button',{name:'发送'})
 fireEvent.click(screen.getByRole('button',{name:'工具与设置'}))
 fireEvent.click(screen.getByText('高级工具'));fireEvent.click(screen.getByText('连接自己的 Codex / Claude CLI'));fireEvent.change(screen.getByLabelText('工作执行器'),{target:{value:'codex'}})
 fireEvent.change(input,{target:{value:'拓展 CSAPP 高速缓存知识'}})
 expect(send.disabled).toBe(true)
 fireEvent.click(screen.getByRole('button',{name:'检测本机 CLI'}))
 await screen.findByText(/尚无实际 MCP 回执/)
 expect(screen.queryByLabelText('归档星系')).toBeNull()
 const cliDetails=screen.getByText(/Codex \/ Claude CLI/).closest('details')
 expect(cliDetails).not.toBeNull()
 fireEvent.click(within(cliDetails!).getByLabelText(galaxy.name))
 fireEvent.click(screen.getByLabelText(/理解外部使用量与计费/))
 fireEvent.click(screen.getByLabelText(/允许生成并预览候选域/))
 fireEvent.click(screen.getByRole('button',{name:'确认独立 CLI 任务授权'}))
 await waitFor(()=>expect(send.disabled).toBe(false))
 expect(screen.getAllByRole('textbox').filter(node=>node.tagName==='TEXTAREA')).toEqual([input])
 return {input,send}
}
test('same workbench composer sends only explicit CLI request without native model credentials',async()=>{
 const {starts,paths}=fixture(true)
 const {input,send}=await open()
 fireEvent.click(send)
 await screen.findByText('已取得实际排队回执；可以查看任务状态。')
 expect(input.value).toBe('')
 expect(starts).toHaveLength(1)
 expect(starts[0]).toMatchObject({intent:'拓展 CSAPP 高速缓存知识',scopeId:'scope-cli',grantId:'grant-cli',grantRevision:1,provider:'codex',shareTitles:false,allowUnknownBilling:true})
 expect(paths.some(x=>x.endsWith('/guide/chat')||x.endsWith('/agent/actions/preview'))).toBe(false)
})
test('failed CLI startup preserves the single draft and does not fall back to native chat',async()=>{
 const {starts,paths}=fixture(false)
 const {input,send}=await open()
 fireEvent.click(send)
 await screen.findByText(/未取得实际排队回执，原草稿保留/)
 expect(input.value).toBe('拓展 CSAPP 高速缓存知识')
 await waitFor(()=>expect(send.disabled).toBe(true))
 expect(starts).toHaveLength(1)
 expect(paths.some(x=>x.endsWith('/guide/chat')||x.endsWith('/agent/actions/preview'))).toBe(false)
})
