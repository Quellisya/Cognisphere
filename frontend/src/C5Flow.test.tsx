import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import {C5Flow} from './C5Flow'
import {c5All,c5Toggle,type C5Task,type C5Item} from './C5Client'
import type {Body} from './BodyEditor'
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
const bodies:Body[]=[{id:'g1',name:'计算机星系',kind:'星系',parent:'',x:-120,y:23,color:'#666'},{id:'p1',name:'原始星球',kind:'天体',celestial:'行星',parent:'g1',x:40,y:72,color:'#aaa'}]
const candidate=(id:string,title:string,dependsOn:string[]=[],status:C5Item['status']='candidate',kind:C5Item['kind']='knowledge'):C5Item=>({id,title,dependsOn,status,kind,reason:'候选理由 '+id,branchId:'b1',level:'concept',matches:[],evidence:[]})
const fixture=():C5Task=>({id:'task-1',status:'partial',version:3,scopeId:'scope-1',skillId:'builtin:analysis',skillVersion:1,mode:'chapters',galaxyId:'g1',planetId:'p1',galaxyIds:['g1'],items:[{...candidate('same','缓存',[],'ambiguous'),matches:[{noteId:'note-a',title:'缓存',planetIds:['p1'],galaxyIds:['g1']},{noteId:'note-b',title:'缓存',planetIds:['p1'],galaxyIds:['g1']}]},candidate('depends','依赖缓存',['same'],'blocked'),{...candidate('other','虚拟内存'),evidence:[{noteId:'note-x',title:'原始材料',sourceVersion:'version-x',offset:4,length:3,excerpt:'证据。'}]},candidate('child','地址映射',['other']),candidate('analogy','类比',[],'candidate','analogy'),candidate('ignore','位置编码')],branches:[{id:'b1',label:'第一章',model:'model-native',status:'ready',candidateIds:['same','depends','other','child','analogy','ignore'],usage:{calls:2,inputChars:1800,outputTokens:64,feeUnknown:false}},{id:'b2',label:'未覆盖第二章',model:'model-native',status:'timeout',reason:'超过实际超时限制',candidateIds:[],usage:{calls:1,inputChars:800,outputTokens:10,feeUnknown:true}}],missing:['第二章 · 超时'],usage:{calls:3,inputChars:2600,outputTokens:74,feeUnknown:true}})
function server(fn:(url:string,data:Record<string,any>)=>Response|Promise<Response>){const requests:{url:string;data:Record<string,any>}[]=[];vi.stubGlobal('fetch',vi.fn(async(url:string,init?:RequestInit)=>{const data=init?.body?JSON.parse(String(init.body)):{};requests.push({url,data});return fn(url,data)}));return requests}
const flow=(props:Partial<Parameters<typeof C5Flow>[0]>={})=>render(<C5Flow path="isolated" token="local" workspaceIdentity="workspace" bodies={bodies} {...props}/>)
test('independent closure excludes ambiguity/blocked/analogy and deselection removes dependents only',()=>{const t=fixture();expect(c5All(t.items)).toEqual(['other','child','ignore']);expect(c5Toggle(t.items,['other','child','ignore'],'other').selected).toEqual(['ignore']);expect(c5Toggle(t.items,[],'child').error).toMatch(/上游/);expect(c5Toggle(t.items,[],'analogy').error).toMatch(/冲突/);expect(c5All([{...candidate('g','星系'),level:'galaxy'},candidate('k','知识',['g'])])).toEqual(['k'])})
test('task actual filters, stable ambiguous note IDs, ignore, exact source reader and C4 handoff without commit',async()=>{
 let t=fixture();const calls=server((url,data)=>{
  if(url.includes('/tasks/task-1?'))return Response.json(t)
  if(url.endsWith('/resolve')){t={...t,version:t.version+1,items:t.items.map(i=>i.id==='same'?{...i,status:'candidate',binding:data.noteId}:i.id==='depends'?{...i,status:'candidate'}:i)};return Response.json(t)}
  if(url.endsWith('/ignore')){t={...t,version:t.version+1,items:t.items.map(i=>i.id===data.itemId?{...i,status:'ignored'}:i)};return Response.json(t)}
  if(url.endsWith('/domain-preview'))return Response.json({proposalId:'actual-c4',version:1,items:[],selected:data.selected})
  throw Error(url)
 });const onOpenDomain=vi.fn(),onOpenNote=vi.fn(),{container}=flow({taskId:'task-1',onOpenDomain,onOpenNote})
 await screen.findByText('超过实际超时限制');const candidateNode=(id:string)=>within(container.querySelector<HTMLElement>(`[data-c5-candidate-id="${id}"]`)!)
 fireEvent.change(candidateNode('same').getByLabelText('已有知识绑定'),{target:{value:'note-b'}});fireEvent.click(candidateNode('same').getByRole('button',{name:'确认所选身份'}));await waitFor(()=>expect(calls.find(r=>r.url.endsWith('/resolve'))?.data).toMatchObject({version:3,itemId:'same',noteId:'note-b'}));await waitFor(()=>expect(container.querySelector('[data-c5-candidate-id="same"]')?.getAttribute('data-c5-candidate-status')).toBe('candidate'))
 fireEvent.click(candidateNode('other').getByText('原始证据 (1) · 追溯片段'));fireEvent.click(candidateNode('other').getByRole('button',{name:'查看原始依据'}));expect(onOpenNote).toHaveBeenCalledWith('note-x',{version:'version-x',offset:4,length:3,excerpt:'证据。'})
 fireEvent.click(candidateNode('ignore').getByRole('button',{name:'忽略此候选'}));fireEvent.click(candidateNode('ignore').getByRole('button',{name:'确认忽略候选'}));await waitFor(()=>expect(container.querySelector('[data-c5-candidate-id="ignore"]')).toBeNull())
 fireEvent.click(screen.getByLabelText('显示探索候选'));expect(container.querySelector('[data-c5-candidate-id]')).toBeNull();fireEvent.click(screen.getByLabelText('显示探索候选'));expect(container.querySelector('[data-c5-candidate-id="other"]')).toBeTruthy();fireEvent.click(screen.getByLabelText('显示已忽略候选'));expect(container.querySelector('[data-c5-candidate-id="ignore"]')?.getAttribute('data-c5-candidate-status')).toBe('ignored')
 fireEvent.click(candidateNode('other').getByLabelText('选择候选 虚拟内存'));fireEvent.click(candidateNode('child').getByLabelText('选择候选 地址映射'));fireEvent.click(screen.getByRole('button',{name:'预览所选知识建域'}));await waitFor(()=>expect(onOpenDomain).toHaveBeenCalledWith('actual-c4'));expect(calls.find(r=>r.url.endsWith('/domain-preview'))?.data).toMatchObject({version:5,selected:['other','child'],galaxyId:'g1',planetId:'p1'});expect(calls.some(x=>x.url.endsWith('/confirm'))).toBe(false)
})
test('explicit scope and preflight not a provider call; start only after confirmation and duplicate guarded',async()=>{
 const calls=server((url,data)=>{
  if(url.includes('/skills?'))return Response.json({skills:[{id:'builtin:analysis',name:'课程建域',version:1,builtin:true}],capabilities:[]})
  if(url.includes('/settings?'))return Response.json({configured:true,mode:'local',nativeTools:'supported',model:'local-model'})
  if(url.includes('/tasks?'))return Response.json([])
  if(url.includes('/scopes/scope-1?'))return Response.json({id:'scope-1',label:'合成范围',galaxyIds:['g1'],remainingCalls:8,remainingInputChars:50000,model:'local-model',service:'local',parentId:null})
  if(url.includes('/materials?'))return Response.json([])
  if(url.endsWith('/preview'))return Response.json({...data,previewToken:'only-preview',model:'local-model',service:'local',expiresAt:Date.now()/1000+100,branches:data.branches.map((b:any)=>({...b,model:'local-model'}))})
  if(url.endsWith('/start'))return Response.json(fixture())
  throw Error(url)
 });flow({scopeId:'scope-1',initialPrompt:'合成注意力，补齐数学前置'});await screen.findByText('合成范围');const button=screen.getByRole('button',{name:'预览分析任务与发送片段'});await waitFor(()=>expect((button as HTMLButtonElement).disabled).toBe(false));fireEvent.click(button);await screen.findByText('分析发送预览 · 尚未调用模型');expect(calls.some(r=>r.url.endsWith('/start'))).toBe(false);expect(calls.find(r=>r.url.endsWith('/preview'))?.data).toMatchObject({scopeId:'scope-1',mode:'chapters',allowPaid:false,branches:[{fragments:[]}]});const confirm=screen.getByRole('button',{name:'确认启动分析'});fireEvent.click(confirm);fireEvent.click(confirm);await screen.findByText('超过实际超时限制');expect(calls.filter(r=>r.url.endsWith('/start'))).toHaveLength(1)
})

