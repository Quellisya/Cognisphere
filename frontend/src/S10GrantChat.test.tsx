import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import {Chat} from './Chat'
import {S10GrantControls} from './S10GrantControls'
import type {GuideSettings} from './GuideClient'
const profile:GuideSettings={mode:'online',model:'synthetic',endpoint:'http://127.0.0.1:11434/v1',address:'https://example.invalid/v1',configured:true,persistent:true,revision:2,connection:'ok',nativeTools:'supported'}
afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear()})
test('one explicit workspace conversation budget actually supplies the same grant to consecutive messages, and revocation stops it',async()=>{
 let grantCalls=0,revoked=false;const wire:any[]=[],create:any[]=[]
 const receipt=()=>({id:'g-live',version:grantCalls+1,state:revoked?'revoked':'active',profileRevision:2,expiresAt:Math.floor(Date.now()/1000)+3600,scopeId:null,conversationId:null,purpose:'conversation',capabilities:['chat'],allowPaid:true,remaining:{calls:12-grantCalls,inputChars:100000-100*grantCalls,outputTokens:24000-2000*grantCalls,feeCents:null},feeUnknown:true,outputPerCall:2000})
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{const route=new URL(input,'http://localhost').pathname,body=init?.body?JSON.parse(String(init.body)):null
  if(route.endsWith('/guide/settings'))return Response.json(profile)
  if(route.endsWith('/journal/drafts/activate'))return Response.json({active:true,legacyAvailable:false})
  if(route.endsWith('/guide/skills'))return Response.json({skills:[],capabilities:[]})
  if(route.endsWith('/agent/grants')){create.push(body);return Response.json(receipt())}
  if(route.endsWith('/agent/grants/g-live/query'))return Response.json(receipt())
  if(route.endsWith('/agent/grants/g-live/revoke')){revoked=true;return Response.json(receipt())}
  if(route.endsWith('/guide/chat')){wire.push(body);grantCalls++;return Response.json({reply:'实际对话 '+grantCalls,agentGrant:receipt()})}
  if(route.endsWith('/api/usage'))return Response.json('')
  return Response.json([])
 }))
 render(<Chat token="t" path="C:/fixture" workspaceIdentity="isolated" scopedGuide locate={()=>{}}/>)
 const input=screen.getByRole<HTMLTextAreaElement>('textbox',{name:'消息'});await waitFor(()=>expect(input.disabled).toBe(false))
 fireEvent.click(screen.getByRole('button',{name:'工具与设置'}));fireEvent.click(screen.getByText('高级工具'));fireEvent.click(screen.getByText('指定私有资料或管理以前的任务'));const creation=await screen.findByTestId('v2r-s10-grant-creation') as HTMLDetailsElement;expect(creation.open).toBe(false);expect(create).toHaveLength(0);fireEvent.click(creation.querySelector('summary')!);await waitFor(()=>expect(creation.open).toBe(true));const createButton=await screen.findByTestId('v2r-s10-grant-create')
 fireEvent.click(screen.getByLabelText('明确允许在上述预算内产生在线费用'));fireEvent.click(createButton)
 await screen.findByText(/普通对话 · 已授权/);expect(create).toHaveLength(1);expect(create[0]).toMatchObject({purpose:'conversation',allowPaid:true,capabilities:['chat']})
 for(let i=1;i<=2;i++){fireEvent.change(input,{target:{value:`解释实际概念 ${i}`}});fireEvent.click(screen.getByRole('button',{name:'发送'}));await screen.findByText(`实际对话 ${i}`)}
 expect(wire).toHaveLength(2);expect(wire.every(r=>r.grantId==='g-live'&&!r.allowPaid)).toBe(true);expect(create).toHaveLength(1)
 fireEvent.click(screen.getByRole('button',{name:'工具与设置'}));if(!screen.queryByTestId('v2r-s10-grant-revoke'))fireEvent.click(screen.getByText(/高级工具/));fireEvent.click(await screen.findByTestId('v2r-s10-grant-revoke'))
 await screen.findByText(/普通对话 · 已撤销/);fireEvent.change(input,{target:{value:'解释撤回后的概念'}});expect((screen.getByRole('button',{name:'发送'}) as HTMLButtonElement).disabled).toBe(true);expect(wire).toHaveLength(2)
})

test('explicit task mode opens only its grant creation controls without granting anything',async()=>{
 const onGrant=vi.fn()
 render(<S10GrantControls path='synthetic' token='t' profile={profile} grant={undefined} onGrant={onGrant} taskMode onTaskModeChange={()=>{}}/>)
 const creation=await screen.findByTestId('v2r-s10-grant-creation') as HTMLDetailsElement
 await waitFor(()=>expect(creation.open).toBe(true));expect((screen.getByTestId('v2r-s10-grant-create') as HTMLButtonElement).disabled).toBe(true);expect(onGrant).not.toHaveBeenCalled()
})
