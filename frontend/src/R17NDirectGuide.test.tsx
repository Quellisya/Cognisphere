import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import {Chat} from './Chat'
afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear()})
test('configured service enables once from settings, then two composer sends use the native agent without grant or scope forms',async()=>{
 let enabled=false,enableCalls=0,revoked=false;const requests:string[]=[]
 const profile=()=>({mode:'local',directManaged:enabled||revoked,directEnabled:enabled,model:'fixture',address:'https://example.invalid/v1',endpoint:'http://127.0.0.1:11434/v1',configured:true,persistent:true,revision:2,connection:'ok',nativeTools:enabled?'supported':'untested'})
 const caps=['chat','skill-preview','domain-draft','knowledge-expand']
 const receipt=()=>({direct:true,id:'direct-1',scopeId:'blank',version:1+requests.length,state:revoked?'revoked':'active',purpose:'task',capabilities:caps,conversationId:null,allowPaid:false,profileRevision:2,expiresAt:Date.now()/1000+3600,remaining:{calls:11-requests.length,inputChars:95000,outputTokens:22000,feeCents:null},outputPerCall:2000})
 const session=()=>!enabled?{grant:null,scope:null}:{grant:{receipt:receipt(),approved:{purpose:'task',scopeId:'blank',conversationId:null,allowPaid:false,capabilities:caps,maxFeeCents:null,maxCalls:12,maxInputChars:100000,maxOutputTokens:24000,ttlSeconds:3600}},scope:{id:'blank',parentId:null,label:'直接向导',noteIds:[],galaxyIds:[],active:true,remainingCalls:11,remainingInputChars:100000}}
 const routes:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{const route=new URL(input,'http://localhost').pathname;routes.push(route);const p=init?.body?JSON.parse(String(init.body)):null
  if(route.endsWith('/guide/settings'))return Response.json(profile())
  if(route.endsWith('/grants/direct/status'))return Response.json(session())
  if(route.endsWith('/grants/direct/enable')){enableCalls++;enabled=true;return Response.json(session())}
  if(route.endsWith('/agent/grants/direct-1/query'))return Response.json(receipt())
  if(route.endsWith('/agent/grants/direct-1/revoke')){revoked=true;enabled=false;return Response.json(receipt())}
  if(route.endsWith('/agent/actions/preview')){expect(p.scopeId).toBe('blank');expect(p.grantId).toBe('direct-1');requests.push(p.prompt);return Response.json({kind:'chat',message:'答复 '+requests.length,toolReceipt:{callId:'call'+requests.length,writesPerformed:0}})}
  if(route.endsWith('/journal/drafts/activate'))return Response.json({active:true,legacyAvailable:false})
  if(route.endsWith('/guide/skills'))return Response.json({skills:[],capabilities:[]})
  if(route.endsWith('/api/usage'))return Response.json('')
  return Response.json([])
 }))
 render(<Chat token="t" path="D:/synthetic" workspaceIdentity="fixture" scopedGuide locate={()=>{}}/>)
 const input=screen.getByRole<HTMLTextAreaElement>('textbox',{name:'消息'});await waitFor(()=>expect(input.disabled).toBe(false))
 fireEvent.click(screen.getByRole('button',{name:'工具与设置'}));fireEvent.click(await screen.findByRole('button',{name:'配置 AI'}))
 fireEvent.click(await screen.findByRole('button',{name:/启用直接向导/}));await screen.findByText('直接向导已启用。输入你的请求即可。')
 for(let i=1;i<=2;i++){fireEvent.change(input,{target:{value:'解释机器学习 '+i}});fireEvent.click(screen.getByRole('button',{name:'发送'}));await screen.findByText('答复 '+i)}
 expect(enableCalls).toBe(1);expect(requests.length).toBe(2);expect(routes).not.toContain('/api/v2/agent/grants');expect(routes).not.toContain('/api/v2/guide/scopes')
 fireEvent.click(screen.getByRole('button',{name:'工具与设置'}));fireEvent.click(screen.getByRole('button',{name:'关闭直接向导'}));await screen.findByText('向导已关闭；不会再发起请求。')
 fireEvent.click(screen.getByRole('button',{name:'工具与设置'}));fireEvent.change(input,{target:{value:'随便聊聊'}})
 const disabled=screen.getByRole<HTMLButtonElement>('button',{name:'发送'});expect(disabled.disabled).toBe(true);fireEvent.click(disabled)
 expect(requests.length).toBe(2);expect(routes).not.toContain('/api/v2/guide/chat')
})
