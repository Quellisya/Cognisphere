import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import {Chat} from './Chat'
afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear()})
test('configured composer drafts editable route; one business save, lost response replays same confirmation, no grant form',async()=>{
 let enabled=true,enableCalls=0,revoked=false;const requests:string[]=[]
 const profile=()=>({mode:'local',directManaged:enabled||revoked,directEnabled:enabled,model:'fixture',address:'https://example.invalid/v1',endpoint:'http://127.0.0.1:11434/v1',configured:true,persistent:true,revision:2,connection:'ok',nativeTools:enabled?'supported':'untested'})
 const caps=['chat','skill-preview','domain-draft','knowledge-expand']
 const receipt=()=>({direct:true,id:'direct-1',scopeId:'blank',version:1+requests.length,state:revoked?'revoked':'active',purpose:'task',capabilities:caps,conversationId:null,allowPaid:false,profileRevision:2,expiresAt:Date.now()/1000+3600,remaining:{calls:11-requests.length,inputChars:95000,outputTokens:22000,feeCents:null},outputPerCall:2000})
 const session=()=>!enabled?{grant:null,scope:null}:{grant:{receipt:receipt(),approved:{purpose:'task',scopeId:'blank',conversationId:null,allowPaid:false,capabilities:caps,maxFeeCents:null,maxCalls:12,maxInputChars:100000,maxOutputTokens:24000,ttlSeconds:3600}},scope:{id:'blank',parentId:null,label:'直接向导',noteIds:[],galaxyIds:[],active:true,remainingCalls:11,remainingInputChars:100000}}
 const keys:string[]=[],draft={types:['知识'],scope:'建议路线',outcome:'独立解释局部性',deadline:'2027-01-05',dayBudgetMinutes:null,restDays:[],stageRecords:[{title:'解释高速缓存',knowledgeId:'k-1'}],conditionMode:'all',conditions:[{kind:'independent-criterion',label:'解释',operator:'verified'}]}
 const goal={...draft,id:'g-1',revision:1,state:'active',currentStatus:'pending',history:[],evidence:[],assessment:{conditions:[],metrics:{mock:[],official:[],independent:[]}}}
 const routes:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{const route=new URL(input,'http://localhost').pathname;routes.push(route);const p=init?.body?JSON.parse(String(init.body)):null
  if(route.endsWith('/guide/settings'))return Response.json(profile())
  if(route.endsWith('/grants/direct/status'))return Response.json(session())
  if(route.endsWith('/grants/direct/enable')){enableCalls++;enabled=true;return Response.json(session())}
  if(route.endsWith('/agent/grants/direct-1/query'))return Response.json(receipt())
  if(route.endsWith('/agent/grants/direct-1/revoke')){revoked=true;enabled=false;return Response.json(receipt())}
  if(route.endsWith('/agent/actions/preview')){requests.push(p.prompt);return Response.json({kind:'route-draft',routeDraft:draft,toolReceipt:{callId:'native',writesPerformed:0,confirmationRequired:true,tool:'learning.goal.draft'}})}
  if(route.endsWith('/goals/preview')){expect(p.draft.scope).toBe('修改后的名称');return Response.json({operation:'create',previewToken:'preview-id',after:goal,impact:{},blocking:[]})}
  if(route.endsWith('/goals/confirm')){keys.push(p.requestKey);if(keys.length===1)throw new Error('暂时断线');return Response.json({operation:'create',goal,changeId:'change-id',workspaceId:'w'})}
  if(route.endsWith('/journal/drafts/activate'))return Response.json({active:true,legacyAvailable:false})
  if(route.endsWith('/guide/skills'))return Response.json({skills:[],capabilities:[]})
  if(route.endsWith('/api/usage'))return Response.json('')
  return Response.json([])
 }))
 render(<Chat token="t" path="D:/synthetic" workspaceIdentity="fixture" scopedGuide locate={()=>{}}/>)
 const input=screen.getByRole<HTMLTextAreaElement>('textbox',{name:'消息'});await waitFor(()=>expect(input.disabled).toBe(false))
 fireEvent.change(input,{target:{value:'制定高速缓存路线'}});const send=screen.getByRole<HTMLButtonElement>('button',{name:'发送'});await waitFor(()=>expect(send.disabled).toBe(false));fireEvent.click(send)
 await screen.findByRole('region',{name:'学习路线草案'});expect(requests).toEqual(['制定高速缓存路线'])
 fireEvent.click(screen.getByText('调整路线'));fireEvent.change(screen.getByLabelText('路线名称'),{target:{value:'修改后的名称'}})
 fireEvent.click(screen.getByRole('button',{name:'保存这条路线'}));await screen.findByRole('alert')
 fireEvent.click(screen.getByRole('button',{name:'重试保存'}));await screen.findByRole('region',{name:'路线已保存'})
 expect(keys).toHaveLength(2);expect(keys[0]).toBe(keys[1]);expect(routes.filter(r=>r.endsWith('/goals/preview'))).toHaveLength(1)
 expect(enableCalls).toBe(0);expect(routes).not.toContain('/api/v2/guide/scopes')
})
