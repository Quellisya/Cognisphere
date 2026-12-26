import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,within} from '@testing-library/react'
import {useState} from 'react'
import {ScopedGuideSettings} from './OnlineSettings'
import {Chat} from './Chat'
import {GuideSuggestions} from './V2RGuideSuggestions'
import type {GuideSettings,GuideState} from './GuideClient'
const offline:GuideSettings={mode:'skip',model:'',endpoint:'http://127.0.0.1:11434/v1',address:'https://api.example.com/v1',configured:false,persistent:true,revision:0,connection:'untested',nativeTools:'untested'}
const online:GuideSettings={...offline,mode:'online',model:'test-model',configured:true,onlineConfigured:true,revision:2}
const path='C:/isolated';afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear()})
function SettingsHarness(){const [saved,setSaved]=useState(offline);return <ScopedGuideSettings path={path} token="token" saved={saved} onSaved={setSaved}/>}
test('graphical config only writes explicitly, masks key, tests fixed endpoint and requires online cost authorization',async()=>{
 let profile=offline;const calls:{url:string,body?:any}[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{const body=init?.body&&JSON.parse(String(init.body));calls.push({url:input,body});
   if(input.endsWith('/settings')&&init?.method==='PUT'){profile={...online};return Response.json(profile)}
   if(input.endsWith('/test')){profile={...profile,connection:'ok'};return Response.json({kind:'connection',status:'ok',message:'连接成功'})}
   if(input.includes('/settings?'))return Response.json(profile)
   return new Response(null,{status:404})
 }))
 render(<SettingsHarness/>);fireEvent.click(screen.getByRole('button',{name:'在线 API'}))
 fireEvent.change(screen.getByLabelText('模型名称'),{target:{value:'test-model'}})
 fireEvent.change(screen.getByLabelText('服务地址'),{target:{value:'https://api.example.com/v1'}})
 fireEvent.change(screen.getByLabelText('API 密钥'),{target:{value:'fake-secret'}})
 expect(calls).toHaveLength(0);expect((screen.getByLabelText('API 密钥') as HTMLInputElement).type).toBe('password')
 fireEvent.click(screen.getByRole('button',{name:'保存配置'}));await screen.findByText('已保存配置。请显式测试连接。')
 expect(calls[0].body).toMatchObject({path,mode:'online',address:'https://api.example.com/v1',model:'test-model',key:'fake-secret',expectedRevision:0})
 expect((screen.getByLabelText('API 密钥') as HTMLInputElement).value).toBe('')
 const testButton=screen.getByRole('button',{name:'测试连接'}) as HTMLButtonElement;expect(testButton.disabled).toBe(true)
 fireEvent.click(screen.getByLabelText('授权本次付费测试（可能产生费用）'));fireEvent.click(testButton)
 await screen.findByText('连接成功');expect(calls.find(c=>c.url.endsWith('/test'))?.body).toEqual({path,kind:'connection',allowPaid:true})
})
test('workspace guide recovers draft, no model call before explicit paid send, then note and suggestion require explicit action',async()=>{
 let state:GuideState={revision:0,prompt:'恢复的草稿',suggestions:[]};const calls:{url:string,body?:any}[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{const body=init?.body&&JSON.parse(String(init.body));calls.push({url:input,body});
   if(input.includes('/guide/settings?'))return Response.json(online)
   if(input.endsWith('/journal/drafts/activate'))return Response.json({active:true,legacyAvailable:true})
   if(input.includes('/journal/drafts/legacy?'))return Response.json({prompt:state.prompt,revision:state.revision,available:true})
   if(input.includes('/guide/state?'))return Response.json(state)
   if(input.endsWith('/guide/draft')){state={...state,revision:Number(state.revision)+1,prompt:body.prompt};return Response.json(state)}
   if(input.endsWith('/guide/chat'))return Response.json({reply:'实际模型回复',replyOrigin:{replyId:'reply-1',receipt:'signed-origin'}})
   if(input.includes('/guide/skills?'))return Response.json({skills:[],capabilities:[]})
   if(input.includes('/guide/materials')||input.includes('/goals')||input.includes('/analogies'))return Response.json([])
   if(input.includes('/guide/suggestions'))return Response.json({...state,suggestions:[{id:'s',text:body.text,source:body.source,status:'pending'}]})
   if(input.endsWith('/guide/ai-note'))return Response.json({id:'note',metadata:{kind:'ai',replyId:'reply-1'}})
   if(input.includes('/api/usage'))return Response.json('')
   return Response.json({})
 }))
 render(<Chat token="token" path={path} scopedGuide locate={()=>{}} bodies={[]}/>)
 const field=await screen.findByRole('textbox',{name:'消息'});fireEvent.click(screen.getByRole('button',{name:'工具与设置'}));fireEvent.click(await screen.findByRole('button',{name:'恢复独立旧版正常草稿'}));await vi.waitFor(()=>expect((field as HTMLTextAreaElement).value).toBe('恢复的草稿'))
 await screen.findByText('在线 API · test-model');expect(calls.some(c=>c.url.endsWith('/guide/chat'))).toBe(false)
 const send=screen.getByRole('button',{name:'发送'}) as HTMLButtonElement;expect(send.disabled).toBe(true)
 fireEvent.click(screen.getByLabelText('授权本次在线调用（可能产生费用）'));fireEvent.click(send)
 await screen.findByText('实际模型回复');expect(calls.find(c=>c.url.endsWith('/guide/chat'))?.body).toEqual({path,prompt:'恢复的草稿',language:'',style:'',memories:[],allowPaid:true})
 expect(calls.some(c=>c.url.endsWith('/guide/ai-note')||c.url.endsWith('/suggestions'))).toBe(false)
 fireEvent.click(screen.getByRole('button',{name:'保存为 AI 笔记（待整理）'}));expect(calls.some(c=>c.url.endsWith('/guide/ai-note'))).toBe(false)
 fireEvent.change(screen.getByLabelText('候选主题（可选）'),{target:{value:'候选主题'}});fireEvent.click(screen.getByRole('button',{name:'确认保存 AI 笔记'}));await screen.findByText('已另存 AI 笔记，未自动归类或建立知识关系。')
 expect(calls.find(c=>c.url.endsWith('/guide/ai-note'))?.body).toEqual({path,body:'实际模型回复',replyId:'reply-1',receipt:'signed-origin',candidateTopic:'候选主题'})
 fireEvent.click(screen.getByRole('button',{name:'保存为建议'}));await screen.findByText('已记录到统一建议区，可在向导工具或设置中查看。')
 expect(calls.find(c=>c.url.endsWith('/suggestions'))?.body).toMatchObject({path,text:'实际模型回复',source:'向导回复'})
})
test('unified suggestions can snooze and restore one existing entry without writing knowledge',async()=>{
 let state:GuideState={revision:1,prompt:'',suggestions:[{id:'s',text:'待审建议',source:'向导回复',status:'pending'}]};const calls:any[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{if(init?.method==='PATCH'){const body=JSON.parse(String(init.body));calls.push(body);state={...state,revision:Number(state.revision)+1,suggestions:state.suggestions.map(s=>({...s,status:body.status}))};return Response.json(state)}return Response.json(state)}))
 render(<GuideSuggestions path={path} token="token"/>);await screen.findByText('待审建议')
 const row=screen.getByText('待审建议').closest('li')!;fireEvent.click(within(row).getByRole('button',{name:'暂缓'}));await vi.waitFor(()=>expect(calls).toEqual([{path,status:'snoozed',expectedRevision:1}]))
 fireEvent.click(within(screen.getByRole('navigation',{name:'建议状态'})).getByRole('button',{name:'暂缓'}));fireEvent.click(within(await screen.findByText('待审建议').then(el=>el.closest('li')!)).getByRole('button',{name:'恢复待处理'}));await vi.waitFor(()=>expect(calls[1]).toEqual({path,status:'pending',expectedRevision:2}))
})


test('selected versioned Skill is explicit, passes native tool receipt through pinned chat and never auto-sends',async()=>{
 const skill={id:'builtin:scope',name:'范围探测',version:1,builtin:true,instructions:'只读',capabilities:['inspect_scope']};const local={...offline,mode:'local',model:'stub',configured:true,nativeTools:'supported',revision:1}
 let state:GuideState={revision:0,prompt:'',suggestions:[]};const calls:any[]=[],noteCalls:any[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{const body=init?.body&&JSON.parse(String(init.body));
   if(input.includes('/guide/settings?'))return Response.json(local)
   if(input.includes('/guide/state?'))return Response.json(state)
   if(input.endsWith('/guide/draft')){state={...state,revision:Number(state.revision)+1,prompt:body.prompt};return Response.json(state)}
   if(input.endsWith('/guide/chat')){calls.push(body);return Response.json({reply:'范围预览',skill:{id:skill.id,version:1},toolReceipt:{callId:'actual-call',tool:'inspect_scope',status:'preview-only',confirmationRequired:true},followup:true,replyOrigin:{replyId:'skill-reply',receipt:'skill-signed'}})}
   if(input.endsWith('/guide/ai-note')){noteCalls.push(body);return Response.json({id:'ai-note',metadata:{kind:'ai',replyId:'skill-reply'}})}
   if(input.includes('/guide/skills?'))return Response.json({skills:[skill],capabilities:[]})
   if(input.includes('/guide/skills/'))return Response.json(skill)
   if(input.includes('/guide/materials')||input.includes('/goals')||input.includes('/analogies'))return Response.json([])
   if(input.includes('/api/usage'))return Response.json('')
   return Response.json({})
 }))
 render(<Chat token="token" path={path} scopedGuide locate={()=>{}} bodies={[]}/>);await screen.findByText('本地兼容服务 · stub')
 fireEvent.click(screen.getByRole('button',{name:'工具与设置'}))
 fireEvent.click(screen.getByText('Skill 工作流'));const list=await screen.findByRole('group',{name:'可用 Skills'});fireEvent.click(within(list).getByRole('button',{name:/范围探测/}))
 fireEvent.click(await screen.findByRole('button',{name:'在对话中 @Skill'}));expect(calls).toHaveLength(0)
 const input=screen.getByRole('textbox',{name:'消息'}) as HTMLTextAreaElement;expect(input.value).toContain('@Skill builtin:scope')
 fireEvent.click(screen.getByRole('button',{name:'发送'}));await screen.findByText(/只读工具回执：inspect_scope · actual-call/)
 expect(calls[0]).toMatchObject({path,skillId:skill.id,skillVersion:1,memories:[]});expect(calls[0].prompt).toContain('@Skill builtin:scope');expect(calls).toHaveLength(1);expect(noteCalls).toHaveLength(0)
 fireEvent.click(screen.getByRole('button',{name:'保存为 AI 笔记（待整理）'}));fireEvent.click(screen.getByRole('button',{name:'确认保存 AI 笔记'}));await screen.findByText('已另存 AI 笔记，未自动归类或建立知识关系。');expect(noteCalls).toEqual([{path,body:'范围预览',replyId:'skill-reply',receipt:'skill-signed'}])
})
