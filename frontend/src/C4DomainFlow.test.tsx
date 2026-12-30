import {DisplayContext,translateInterfaceText} from './Display'
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import {C4DomainFlow} from './C4DomainFlow'
import {C4PlanetPicker} from './C4PlanetPicker'
import {Sharing} from './Sharing'
import type {C4Draft,C4Plan} from './C4DomainClient'
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
const draft:C4Draft={mode:'planet',title:'合成主题',definition:'机制定义',scope:'两章',route:'基础→应用',galaxyName:'计算机',planetName:'缓存',visualType:'temperate-coast',knowledge:[{id:'k1',name:'概念一'},{id:'k2',name:'概念二',dependsOn:['k1']}],relations:[]}
const fixture=(mode='planet',version=1,selected=['galaxy','planet'],d=draft):C4Plan=>({proposalId:'fixture-plan',version,status:'preview',mode,origin:'native',title:'合成主题',selected,items:[{id:'galaxy',kind:'galaxy',name:'计算机',action:'create',allowed:true,dependsOn:[]},{id:'planet',kind:'planet',name:'缓存',action:'create',allowed:true,dependsOn:['galaxy']},...d.knowledge.map(k=>({id:k.id,kind:'knowledge',name:k.name,action:'create',allowed:true,dependsOn:['planet',...k.dependsOn??[]]}))],blocking:[],bodiesBefore:[],bodiesAfter:[],draft:d,visualType:d.visualType,environmentRecipe:{version:1,visualType:d.visualType!,seed:123456},expiresAt:Date.now()/1000+200})
function server(fn:(url:string,body:Record<string,any>)=>Response|Promise<Response>){const requests:{url:string;body:Record<string,any>}[]=[];vi.stubGlobal('fetch',vi.fn(async(url:string,init?:RequestInit)=>{const body=init?.body?JSON.parse(String(init.body)):{};requests.push({url,body});return fn(url,body)}));return requests}
const flow=(opts:Partial<Parameters<typeof C4DomainFlow>[0]>={})=>render(<C4DomainFlow path="isolated" token="local" workspaceIdentity="workspace" bodies={[]} {...opts}/>)

test('two-sided candidate editing changes the second title and an actual visual key only through a CAS preview; ordinary mode does not authorize knowledge',async()=>{
 let p=fixture();let finish:((r:Response)=>void)|undefined
 const requests=server((url,body)=>{
  if(url.includes('/proposals?'))return Response.json({proposals:[p]})
  if(url.endsWith('/preview')){p=fixture(body.mode,p.version+1,body.selected,{...draft,...body});return Response.json(p)}
  if(url.endsWith('/confirm'))return new Promise(resolve=>{finish=resolve})
  throw Error(url)
 })
 const applied=vi.fn(),{container}=flow({proposalId:p.proposalId,onApplied:applied})
 expect(await screen.findByText(/普通建星只正式创建/)).toBeTruthy()
 const secondChoice=container.querySelector<HTMLInputElement>('[data-c4-item-id="k2"] input')!;expect(secondChoice.disabled).toBe(false);expect(secondChoice.checked).toBe(false)
 fireEvent.click(screen.getByRole('button',{name:'继续修改方案'}))
 fireEvent.change(screen.getByRole('textbox',{name:'第 2 项知识名称'}),{target:{value:'第二项已修订'}})
 fireEvent.click(screen.getByRole('radio',{name:'岩谷高地'}))
 fireEvent.click(screen.getByRole('button',{name:'生成建域预览'}))
 await screen.findByText('实际差异已生成，尚未收录。')
 expect(requests.filter(r=>r.url.endsWith('/preview')).at(-1)?.body).toMatchObject({proposalId:'fixture-plan',expectedVersion:1,mode:'planet',visualType:'rocky-highland',selected:['galaxy','planet'],knowledge:[{name:'概念一'},{name:'第二项已修订'}]})
 const approve=screen.getByRole('button',{name:'确认建立星球'});fireEvent.click(approve);fireEvent.click(approve)
 expect(requests.filter(r=>r.url.endsWith('/confirm'))).toHaveLength(1)
 finish?.(Response.json({changeId:'confirmed',proposalId:'fixture-plan',version:2,bodies:[],focusId:'planet',remainingCandidates:['k1','k2']}))
 await waitFor(()=>expect(applied).toHaveBeenCalledTimes(1))
})

test('paused proposal has no fake details; restoring rechecks the same proposal and a deselection removes only its dependent candidates',async()=>{
 let p=fixture('domain',4,['galaxy','planet','k1','k2'],{...draft,mode:'domain'});p={proposalId:p.proposalId,version:p.version,mode:p.mode,title:p.title,status:'paused',selected:p.selected,draft:p.draft} as C4Plan
 const requests=server((url,body)=>{if(url.includes('/proposals?'))return Response.json({proposals:[p]});if(url.endsWith('/preview')){p=fixture('domain',p.version+1,body.selected??p.selected,{...draft,mode:'domain'});return Response.json(p)}throw Error(url)})
 const {container}=flow({proposalId:p.proposalId});fireEvent.click(await screen.findByRole('button',{name:'恢复并重新预览'}))
 await screen.findByRole('button',{name:'确认收录所选项目'})
 fireEvent.click(container.querySelector('[data-c4-item-id="k1"] input')!)
 await waitFor(()=>expect(requests.filter(x=>x.url.endsWith('/preview'))).toHaveLength(2))
 expect(requests.filter(x=>x.url.endsWith('/preview'))[1].body).toMatchObject({proposalId:'fixture-plan',expectedVersion:5,selected:['galaxy','planet']})
 await waitFor(()=>expect(container.querySelector('[data-c4-proposal-version="6"]')).toBeTruthy())
 expect(container.querySelector<HTMLInputElement>('[data-c4-item-id="k2"] input')?.checked).toBe(false)
})

test('unclear purpose never commits; clarification reuses the same server-side material without duplicating its original text',async()=>{
 let p:C4Plan|undefined
 const requests=server((url,body)=>{if(url.includes('/proposals?'))return Response.json({proposals:p?[p]:[]});if(url.endsWith('/material-preview')){p={...fixture('material',(p?.version??0)+1,['archive']),visualType:undefined,environmentRecipe:undefined,draft:{purpose:body.purpose} as unknown as C4Draft,items:[{id:'archive',kind:'archive',name:'唯一原文',action:'create',dependsOn:[],allowed:true}],blocking:body.purpose==='unknown'?['请先明确用途']:[]};return Response.json(p)}throw Error(url)})
 flow({initialMode:'material'})
 fireEvent.change(screen.getByRole('textbox',{name:'原文来源'}),{target:{value:'测试材料'}});fireEvent.change(screen.getByRole('textbox',{name:'资料原文'}),{target:{value:'本机资料原文'}})
 fireEvent.click(screen.getByRole('button',{name:'预览资料处理'}));expect((await screen.findByRole('button',{name:'确认所选资料处理'}) as HTMLButtonElement).disabled).toBe(true)
 fireEvent.click(screen.getByRole('button',{name:'继续修改方案'}));fireEvent.change(screen.getByRole('combobox',{name:'导入用途'}),{target:{value:'historical'}});fireEvent.click(screen.getByRole('button',{name:'预览资料处理'}))
 await waitFor(()=>expect(requests.filter(r=>r.url.endsWith('/material-preview'))).toHaveLength(2))
 expect(requests.filter(r=>r.url.endsWith('/material-preview'))[1].body).toMatchObject({proposalId:'fixture-plan',expectedVersion:1,purpose:'historical',selected:['archive']})
 expect(requests.filter(r=>r.url.endsWith('/material-preview'))[1].body).not.toHaveProperty('body');expect(requests.some(r=>r.url.endsWith('/confirm'))).toBe(false)
})

test('public v2 metadata starts unchecked; explicit preview precedes selection and actual import',async()=>{
 HTMLDialogElement.prototype.showModal=function(){this.open=true};HTMLDialogElement.prototype.close=function(){this.open=false;this.dispatchEvent(new Event('close'))}
 let p:C4Plan|undefined
 const template={format:'cognisphere.public.v2',nodes:[{id:'p',parent:'',name:'公开星系'}],resources:[],routes:[],attachments:[{node:'p',name:'附件目录',mediaType:'image/png',kind:'metadata-only'}]}
 const requests=server((url,body)=>{if(url.endsWith('/catalog'))return Response.json({resources:[],routes:[]});if(url.endsWith('/public-preview')){const selected=body.selected??[],items=[{id:'p',kind:'public-node',name:'公开星系',action:'create',dependsOn:[],allowed:true},{id:'metadata:0',kind:'public-metadata',name:'附件目录（仅目录，不含原件）',action:'reference',dependsOn:['p'],allowed:true}];p={...fixture('public',(p?.version??0)+1,selected),items,visualType:undefined,environmentRecipe:undefined,blocking:selected.length?[]:['尚未选择']};return Response.json(p)}if(url.endsWith('/confirm'))return Response.json({changeId:'public-commit',bodies:[],focusId:'',publicMetadataCount:1});throw Error(url)})
 const applied=vi.fn(),{container}=render(<Sharing path="isolated" token="local" bodies={[]} onApplied={applied}/>);fireEvent.click(screen.getByRole('button',{name:'公开模板'}));fireEvent.click(await screen.findByRole('button',{name:'导入模板'}))
 const file=new File(['{}'],'template.json',{type:'application/json'});Object.defineProperty(file,'text',{value:async()=>JSON.stringify(template)});fireEvent.change(screen.getByLabelText('模板文件'),{target:{files:[file]}})
 await screen.findByRole('button',{name:'确认导入选中项'});expect((container.querySelector('[data-c4-item-id="metadata:0"] input') as HTMLInputElement).checked).toBe(false)
 expect(requests.filter(x=>x.url.endsWith('/public-preview'))[0].body).toMatchObject({template,selected:[]})
 fireEvent.click(container.querySelector('[data-c4-item-id="p"] input')!);await waitFor(()=>expect(container.querySelector('[data-c4-proposal-version="2"]')).toBeTruthy())
 fireEvent.click(container.querySelector('[data-c4-item-id="metadata:0"] input')!);await waitFor(()=>expect(container.querySelector('[data-c4-proposal-version="3"]')).toBeTruthy())
 expect(requests.filter(x=>x.url.endsWith('/public-preview')).at(-1)?.body.selected).toEqual(['p','metadata:0']);fireEvent.click(screen.getByRole('button',{name:'确认导入选中项'}));await waitFor(()=>expect(applied).toHaveBeenCalledTimes(1))
})

test('A0 English domain editor and preview preserve the original knowledge, scope and wire enums',async()=>{
 let p:C4Plan|undefined
 const requests=server((url,body)=>{
  if(url.includes('/proposals?'))return Response.json({proposals:p?[p]:[]})
  if(url.endsWith('/preview')){p=fixture('domain',1,['galaxy','planet'],body as C4Draft);return Response.json(p)}
  throw Error(url)
 })
 const view=(lang:string)=><DisplayContext.Provider value={s=>translateInterfaceText(lang,s)}><C4DomainFlow path="isolated" token="local" workspaceIdentity="workspace" bodies={[]} initialMode="domain" initialTitle="今日复习"/></DisplayContext.Provider>
 const {rerender}=render(view('en'))
 expect(screen.getByRole('button',{name:'New planet plan'})).toBeTruthy()
 expect(screen.getByText('Define what to build')).toBeTruthy()
 expect(screen.getByRole<HTMLInputElement>('textbox',{name:'Plan topic'}).value).toBe('今日复习')
 fireEvent.change(screen.getByRole('textbox',{name:'Definition'}),{target:{value:'定义（原文）'}})
 fireEvent.change(screen.getByRole('textbox',{name:'Galaxy name'}),{target:{value:'用户星系'}})
 fireEvent.change(screen.getByRole('textbox',{name:'Planet name'}),{target:{value:'用户星球'}})
 fireEvent.click(screen.getByRole('radio',{name:'Rocky highlands'}))
 fireEvent.click(screen.getByRole('button',{name:'Add knowledge item'}))
 fireEvent.change(screen.getByRole('textbox',{name:'Item 1 knowledge name'}),{target:{value:'学习路线'}})
 fireEvent.click(screen.getByRole('button',{name:'Add knowledge item'}))
 fireEvent.change(screen.getByRole('textbox',{name:'Item 2 knowledge name'}),{target:{value:'今日复习'}})
 fireEvent.click(screen.getByRole('button',{name:'Add relationship candidate'}))
 const start=screen.getByRole<HTMLSelectElement>('combobox',{name:'Relationship 1 Source'})
 const target=screen.getByRole<HTMLSelectElement>('combobox',{name:'Relationship 1 Target'})
 const sourceId=[...start.options].find(o=>o.textContent==='学习路线')!.value
 const targetId=[...target.options].find(o=>o.textContent==='今日复习')!.value
 fireEvent.change(start,{target:{value:sourceId}});fireEvent.change(target,{target:{value:targetId}})
 const type=screen.getByRole<HTMLSelectElement>('combobox',{name:'Relationship 1 Type'})
 expect([...type.options].map(o=>[o.value,o.textContent])).toEqual([['依赖','Dependency'],['应用','Application'],['对比','Comparison']])
 fireEvent.change(type,{target:{value:'应用'}})
 rerender(view('zh-CN'))
 expect(screen.getByRole('button',{name:'新建星球方案'})).toBeTruthy()
 expect(screen.getByRole<HTMLInputElement>('textbox',{name:'第 1 项知识名称'}).value).toBe('学习路线')
 expect(screen.getByRole<HTMLSelectElement>('combobox',{name:'关联 1 类型'}).value).toBe('应用')
 rerender(view('en'));fireEvent.click(screen.getByRole('button',{name:'Generate domain preview'}))
 await waitFor(()=>expect(requests.filter(x=>x.url.endsWith('/preview'))).toHaveLength(1))
 const body=requests.find(x=>x.url.endsWith('/preview'))!.body
 expect(body).toMatchObject({mode:'domain',title:'今日复习',definition:'定义（原文）',visualType:'rocky-highland',galaxyName:'用户星系',planetName:'用户星球',knowledge:[{name:'学习路线'},{name:'今日复习'}],relations:[{kind:'应用',source:sourceId,target:targetId}]})
 expect(await screen.findByRole('button',{name:'Confirm planet creation'})).toBeTruthy()
 expect(requests.some(x=>x.url.endsWith('/confirm'))).toBe(false)
})

test('one preview: choosing knowledge pulls visible required dependencies, preserves unselected candidates, and confirms once',async()=>{
 const extended={...draft,knowledge:[...draft.knowledge,{id:'k3',name:'未选知识'}]}
 let p=fixture('planet',1,['galaxy','planet'],extended)
 const requests=server((url,body)=>{
  if(url.includes('/proposals?'))return Response.json({proposals:[p]})
  if(url.endsWith('/preview')){p=fixture(body.mode??p.mode,p.version+1,body.selected,{...extended,mode:body.mode??p.mode});return Response.json(p)}
  if(url.endsWith('/confirm'))return Response.json({changeId:'one-confirm',proposalId:p.proposalId,version:p.version,bodies:[],focusId:'planet',createdKnowledge:[{id:'k1'},{id:'k2'}],remainingCandidates:['k3']})
  throw Error(url)
 })
 const applied=vi.fn(),{container}=flow({proposalId:p.proposalId,onApplied:applied})
 await screen.findByRole('button',{name:'确认建立星球'})
 const box=(id:string)=>container.querySelector<HTMLInputElement>('[data-c4-item-id="'+id+'"] input')!
 expect(box('k2').disabled).toBe(false)
 fireEvent.click(box('k2'))
 await screen.findByRole('button',{name:'确认收录所选项目'})
 expect(requests.filter(r=>r.url.endsWith('/preview'))).toHaveLength(1)
 expect(requests.find(r=>r.url.endsWith('/preview'))?.body).toMatchObject({proposalId:'fixture-plan',expectedVersion:1,mode:'domain',selected:['galaxy','planet','k1','k2']})
 expect(box('k1').checked&&box('k2').checked).toBe(true)
 expect(box('k3').checked).toBe(false)
 expect(requests.some(r=>r.url.endsWith('/confirm'))).toBe(false)
 fireEvent.click(screen.getByRole('button',{name:'确认收录所选项目'}))
 await waitFor(()=>expect(applied).toHaveBeenCalledTimes(1))
 expect(requests.filter(r=>r.url.endsWith('/confirm'))).toHaveLength(1)
 expect(requests.find(r=>r.url.endsWith('/confirm'))?.body).toMatchObject({version:2})
})
