import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,within} from '@testing-library/react'
import {Chat} from './Chat'
import {Sharing} from './Sharing'
import type {Body} from './BodyEditor'
import type {GuideSettings} from './GuideClient'
const path='C:/isolated-c2',token='session'
const bodies:Body[]=[{id:'gal-a',name:'测试星系 A',parent:'',kind:'星系',x:11,y:20,color:'#88ccff'},{id:'gal-b',name:'测试星系 B',parent:'',kind:'星系',x:30,y:20,color:'#88ccff'}]
const profile:GuideSettings={mode:'local',model:'stub',endpoint:'http://127.0.0.1:11434/v1',address:'',configured:true,persistent:false,connection:'ok',nativeTools:'supported',revision:1}
afterEach(()=>{cleanup();vi.unstubAllGlobals();vi.restoreAllMocks();localStorage.clear()})
const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}))
const change=(name:string,value:string)=>fireEvent.change(screen.getByLabelText(name,{exact:true}),{target:{value}})
const scope={id:'scope-1',label:'章节 A',galaxyIds:['gal-a'],noteIds:['note-1'],parentId:null,remainingCalls:2,remainingInputChars:2000,model:'stub',service:profile.endpoint}
const material={id:'note-1',noteId:'note-1',title:'原始测试资料',source:'测试来源',region:'测试星系 A',version:'exact-version',strict:false,shareEligible:true,kind:'original'}
const policies={revision:1,default:{read:'allow',send:'allow'},domains:bodies.map(b=>({id:b.id,name:b.name,read:'allow',send:'allow',overridden:false}))}

test('explicit material task binds one exact source grant; refusal sends nothing, ordinary chat has no grant, policy and scope updates are explicit',async()=>{
 const requests:{url:string,body:any}[]=[];let draft={revision:0,prompt:'解释这个概念',suggestions:[]},remaining=2
 vi.stubGlobal('fetch',vi.fn(async(url:string,init?:RequestInit)=>{let body=init?.body&&JSON.parse(String(init.body));requests.push({url,body});const pathname=new URL(url,'http://localhost').pathname
   if(pathname.endsWith('/guide/settings'))return Response.json(profile)
   if(pathname.endsWith('/journal/drafts/activate'))return Response.json({active:true,legacyAvailable:true})
   if(pathname.endsWith('/journal/drafts/legacy'))return Response.json({prompt:draft.prompt,revision:draft.revision,available:true})
   if(pathname.endsWith('/guide/state'))return Response.json(draft)
   if(pathname.endsWith('/guide/draft')){draft={...draft,revision:draft.revision+1,prompt:body.prompt};return Response.json(draft)}
   if(pathname.endsWith('/library/policies'))return Response.json(policies)
   if(pathname.endsWith('/guide/scopes'))return Response.json({...scope,remainingCalls:remaining})
   if(pathname.endsWith('/guide/scopes/scope-1'))return Response.json({...scope,remainingCalls:remaining})
   if(pathname.endsWith('/guide/scopes/scope-1/tools'))return Response.json({scopeId:scope.id,capabilities:[{id:'search_sources',name:'限定范围检索',available:true}]})
   if(pathname.endsWith('/guide/scopes/scope-1/search'))return Response.json({results:[{...material,agentReadable:true,excerpt:'前文😀深层命中后文',matchOffset:10003,excerptOffset:10000,matchLength:4,matchField:'body'}],total:1,omitted:0})
   if(pathname.endsWith('/guide/scopes/scope-1/notes/note-1'))return Response.json({...material,agentReadable:true,excerpt:'只在本地读取的最小原文'})
   if(pathname.endsWith('/guide/materials'))return Response.json([material,{...material,id:'strict',noteId:'strict',title:'严格本地记录',strict:true,shareEligible:false}])
   if(pathname.endsWith('/guide/grant-preview'))return Response.json({previewToken:'preview',scopeId:scope.id,material:{...material,excerpt:'已明确批准的片段'},service:profile.endpoint,model:'stub',purpose:body.purpose})
   if(pathname.endsWith('/guide/grant-confirm'))return Response.json({grantToken:'one-shot-token',scopeId:scope.id,materialId:material.id,version:material.version,purpose:body.purpose,model:'stub',service:profile.endpoint})
   if(pathname.endsWith('/guide/grant-revoke'))return Response.json({revoked:true})
   if(pathname.endsWith('/guide/chat')){if(remaining<=0)return Response.json({detail:'预算不足'},{status:429});remaining--;return Response.json({reply:'实际回复'})}
   if(pathname.endsWith('/api/usage'))return Response.json('今日 1 次 / 不限')
   if(pathname.includes('/goals')||pathname.includes('/analogies'))return Response.json([])
   return Response.json({})
 }))
 render(<Chat path={path} token={token} scopedGuide bodies={bodies} locate={()=>{}}/>);await screen.findByText('本地兼容服务 · stub');click('工具与设置');fireEvent.click(await screen.findByRole('button',{name:'恢复独立旧版正常草稿'}));await vi.waitFor(()=>expect((screen.getByLabelText('消息') as HTMLTextAreaElement).value).toBe('解释这个概念'))
 fireEvent.click(screen.getByText('资料、权限与预算',{exact:true}));await screen.findByLabelText('任务名称');fireEvent.click(screen.getByText('星系资料权限',{exact:true}));await screen.findByLabelText('权限范围');change('权限范围','gal-b');change('本地检索权限','deny');change('模型资料权限','deny');click('保存资料权限');await screen.findByText(/权限已更新/);expect(requests.find(r=>r.url.endsWith('/library/policies')&&r.body)?.body).toEqual({path,galaxyId:'gal-b',read:'deny',send:'deny',expectedRevision:1})
 change('任务名称','章节 A');fireEvent.click(screen.getByLabelText('测试星系 A',{exact:true}));change('调用预算（次）','2');change('输入预算（字符）','2000');click('建立资料任务')
 await screen.findByTestId('v2r-guide-current-scope');await screen.findByRole('option',{name:/原始测试资料/});click('发现当前任务工具');await screen.findByTestId('v2r-guide-scope-tools');change('搜索来源','测试资料');click('在当前任务中检索');const scopedSearch=await screen.findByTestId('v2r-guide-scope-search');expect(scopedSearch.querySelector('mark')?.textContent).toBe('深层命中');expect(scopedSearch.querySelector('pre')?.getAttribute('data-match-offset')).toBe('10003');click('读取最小片段');await screen.findByText('只在本地读取的最小原文');expect(requests.some(r=>r.url.endsWith('/guide/chat')||r.url.endsWith('/grant-confirm'))).toBe(false);change('搜索来源','')
 change('实际资料来源','strict');expect((screen.getByRole('button',{name:'预览本次外发片段'}) as HTMLButtonElement).disabled).toBe(true)
 change('实际资料来源','note-1');click('预览本次外发片段');await screen.findByTestId('v2r-guide-grant-preview');expect(requests.filter(r=>r.url.endsWith('/grant-confirm')||r.url.endsWith('/guide/chat'))).toHaveLength(0)
 click('工具与设置');expect(screen.queryByRole('button',{name:'确认授权本次片段'})).toBeNull();expect((screen.getByLabelText('消息') as HTMLTextAreaElement).value).toBe('解释这个概念')
 click('工具与设置');expect(requests.filter(r=>r.url.endsWith('/grant-confirm')||r.url.endsWith('/guide/chat'))).toHaveLength(0)
 click('拒绝外发');expect(screen.queryByTestId('v2r-guide-active-grant')).toBeNull();expect(screen.queryByTestId('v2r-guide-grant-preview')).toBeNull()
 click('预览本次外发片段');await screen.findByTestId('v2r-guide-grant-preview');click('确认授权本次片段');await screen.findByTestId('v2r-guide-active-grant')
 expect(requests.find(r=>r.url.endsWith('/grant-confirm'))?.body).toEqual({path,scopeId:scope.id,materialId:material.id,version:material.version,purpose:'解释这个概念',previewToken:'preview'});click('撤销本次资料授权');await screen.findByText(/已撤销本次资料授权/);expect(requests.find(r=>r.url.endsWith('/grant-revoke'))?.body).toEqual({path,grantToken:'one-shot-token'});click('预览本次外发片段');await screen.findByTestId('v2r-guide-grant-preview');click('确认授权本次片段');await screen.findByTestId('v2r-guide-active-grant')
 click('发送');await screen.findByText('实际回复');let chat=requests.filter(r=>r.url.endsWith('/guide/chat'))
 expect(chat[0].body).toEqual({path,prompt:'解释这个概念',language:'',style:'',memories:[],scopeId:scope.id,materialGrant:'one-shot-token'});expect(JSON.stringify(chat[0].body)).not.toContain('已明确批准的片段')
 change('消息','再解释一遍');click('发送');await vi.waitFor(()=>expect(requests.filter(r=>r.url.endsWith('/guide/chat'))).toHaveLength(2));chat=requests.filter(r=>r.url.endsWith('/guide/chat'));expect(chat[1].body.scopeId).toBe(scope.id);expect(chat[1].body.materialGrant).toBeUndefined();click('工具与设置');await screen.findByText(/剩余 0 次调用/);change('消息','预算耗尽后重试');click('发送');await screen.findByText('预算不足');expect((screen.getByLabelText('消息') as HTMLTextAreaElement).value).toBe('预算耗尽后重试')
})

test('public export requires fresh server preview after anonymous replacement and sends exact confirmed package only',async()=>{
 const requests:{url:string;body:any}[]=[];const written:Blob[]=[]
 HTMLDialogElement.prototype.showModal=function(){this.open=true};HTMLDialogElement.prototype.close=function(){this.open=false;this.dispatchEvent(new Event('close'))}
 Object.defineProperty(window,'showSaveFilePicker',{configurable:true,value:vi.fn(async()=>({createWritable:async()=>({write:async(blob:Blob)=>written.push(blob),close:async()=>{},abort:async()=>{}})}))})
 let current:any
 vi.stubGlobal('fetch',vi.fn(async(url:string,init?:RequestInit)=>{const body=init?.body&&JSON.parse(String(init.body));requests.push({url,body});if(url.endsWith('/catalog'))return Response.json({resources:[],routes:[]})
   if(url.endsWith('/preview-export')){const name=body.rename['gal-a']??bodies[0].name;const selected=body.attachments??[];current={format:selected.length?'cognisphere.public.v2':'cognisphere.public.v1',nodes:[{id:'1',name,parent:'',kind:'星系'}],resources:[],routes:[],...(selected.length?{attachments:selected.map((a:any)=>({node:'1',name:a.name,mediaType:'text/plain',kind:'metadata-only'}))}:{})};return Response.json({previewToken:'token-'+requests.length,package:current,items:[{id:'gal-a',publicId:'1',name}],excluded:{personalNotes:1,aiNotes:1,attachments:selected.length?1:2,tags:0,credentials:true,attachmentDetails:[{id:'strict-file',name:'PRIVATE_FILE',reason:'严格本地',nodeIds:['gal-a'],shareEligible:false},...(!selected.length?[{id:'eligible-file',name:'ORIGINAL_NAME',reason:'原件不导出',nodeIds:['gal-a'],shareEligible:true}]:[])]}})}
   if(url.endsWith('/confirm-export'))return Response.json(current)
   return new Response(null,{status:404})
 }))
 try{render(<Sharing path={path} token={token} bodies={bodies}/>);click('公开模板');await vi.waitFor(()=>expect(screen.getByLabelText('测试星系 A',{exact:true}).matches(':disabled')).toBe(false));fireEvent.click(screen.getByLabelText('测试星系 A',{exact:true}));click('预览公开内容');await screen.findByTestId('v2r-public-preview')
  expect(requests.some(r=>r.url.endsWith('/confirm-export'))).toBe(false);expect(written).toEqual([]);click('取消导出');expect(screen.queryByTestId('v2r-public-preview')).toBeNull();expect(requests.some(r=>r.url.endsWith('/confirm-export'))).toBe(false);click('预览公开内容');await screen.findByTestId('v2r-public-preview')
  change('公开名称 · 测试星系 A','中性名称');expect((screen.getByRole('button',{name:'确认并下载公开模板'}) as HTMLButtonElement).disabled).toBe(true)
  fireEvent.click(screen.getByText('核对排除的附件',{exact:true}));const strict=screen.getByText('PRIVATE_FILE · 严格本地').closest('li')!;expect(within(strict).queryByRole('button')).toBeNull();change('公开附件名称 · ORIGINAL_NAME','中性附件');click('加入附件元数据（不含原件）');expect((screen.getByRole('button',{name:'确认并下载公开模板'}) as HTMLButtonElement).disabled).toBe(true)
  click('预览公开内容');await vi.waitFor(()=>expect(screen.getByTestId('v2r-public-preview').getAttribute('data-preview-state')).toBe('ready'));click('确认并下载公开模板')
  await screen.findByText('已导出确认的公开副本，原工作区未修改。');expect(written).toHaveLength(1);expect(requests.filter(r=>r.url.endsWith('/confirm-export'))).toHaveLength(1)
  const approved=requests.find(r=>r.url.endsWith('/confirm-export'))!.body;expect(approved.rename).toEqual({'gal-a':'中性名称'});expect(approved.attachments).toEqual([{id:'eligible-file',nodeId:'gal-a',name:'中性附件'}]);expect(approved.previewToken).toBeTruthy();expect(screen.getByTestId('v2r-public-json').textContent).not.toContain('PRIVATE_FILE');expect(screen.getByTestId('v2r-public-json').textContent).toContain('中性名称');expect(screen.getByTestId('v2r-public-json').textContent).toContain('metadata-only');expect(screen.getByTestId('v2r-public-json').textContent).not.toContain('ORIGINAL_NAME')
 }finally{delete (window as any).showSaveFilePicker}
})
