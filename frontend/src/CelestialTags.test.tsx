import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {CelestialTags,PublicTagPicker} from './CelestialTags'
import {Sharing} from './Sharing'
import {C4PlanReview} from './C4PlanReview'
import type {C4Plan} from './C4DomainClient'
const scope={path:'receiver',token:'local',workspaceId:'ws',profileInstanceId:'i'}
const tag={id:'LOCAL-TAG',bodyId:'planet',name:'PRIVATE NAME',revision:2}
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
it('does not read until requested, sends explicit CAS edit and clears stale data after conflict',async()=>{
 const mock=vi.fn().mockResolvedValueOnce(Response.json({tags:[tag],expectedVersion:'v1'})).mockResolvedValueOnce(Response.json({tags:[],expectedVersion:'v2'})).mockResolvedValueOnce(new Response('',{status:409}))
 vi.stubGlobal('fetch',mock);render(<CelestialTags scope={scope} bodyId="planet"/>)
 expect(mock).not.toHaveBeenCalled();fireEvent.click(screen.getByText('读取当前标签'));await screen.findByText(tag.name)
 fireEvent.click(screen.getByText('移除',{exact:true}));expect(mock).toHaveBeenCalledTimes(1)
 fireEvent.click(screen.getByText('确认移除标签'));await waitFor(()=>expect(screen.queryByText(tag.name)).toBeNull())
 expect(JSON.parse(mock.mock.calls[1][1].body)).toMatchObject({path:'receiver',workspaceId:'ws',profileInstanceId:'i',bodyId:'planet',expectedVersion:'v1',op:'delete',tagId:tag.id})
 fireEvent.change(screen.getByLabelText('新增标签'),{target:{value:'new'}});fireEvent.click(screen.getByText('添加标签'))
 await screen.findByText('标签或工作区状态已变，请重新读取。');expect(screen.queryByLabelText('新增标签')).toBeNull()
})
it('requires an explicit public alias and explicit addition, never defaults to original name',async()=>{
 const mock=vi.fn().mockResolvedValue(Response.json({tags:[tag],expectedVersion:'v1'}));vi.stubGlobal('fetch',mock)
 const change=vi.fn();render(<PublicTagPicker scope={scope} bodies={[{id:'planet',name:'P'}]} choices={[]} change={change}/>)
 fireEvent.change(screen.getByLabelText('读取标签的天体'),{target:{value:'planet'}});fireEvent.click(screen.getByText('读取该天体标签'))
 const add=await screen.findByText('加入公开标签');expect((add as HTMLButtonElement).disabled).toBe(true)
 fireEvent.change(screen.getByLabelText('公开别名 · '+tag.name),{target:{value:'Public alias'}});fireEvent.click(add)
 expect(change).toHaveBeenCalledWith([{id:tag.id,nodeId:'planet',revision:2,name:'Public alias'}])
})
it('bulk select excludes public tags and requires explicit choice',()=>{
 const plan:C4Plan={proposalId:'p',version:1,status:'preview',mode:'public',title:'Fixture',selected:[],items:[{id:'1',kind:'public-node',name:'P',action:'create',dependsOn:[],allowed:true},{id:'public-tag:t1',kind:'public-tag',name:'Label',action:'create',dependsOn:['1'],allowed:true}],blocking:[],bodiesBefore:[],bodiesAfter:[],expiresAt:Math.floor(Date.now()/1000)+1000}
 const select=vi.fn();render(<C4PlanReview plan={plan} busy={false} onSelect={select} onResume={()=>{}} onStatus={()=>{}} onConfirm={()=>{}}/>)
 fireEvent.click(screen.getByText('全选可确认项'));expect(select).toHaveBeenCalledWith(['1'])
 expect((screen.getByLabelText('Label · 新建') as HTMLInputElement).checked).toBe(false)
})

it('Sharing gated export sends exact selected alias, previews v4 and saves identical bytes',async()=>{
 HTMLDialogElement.prototype.showModal=function(){this.open=true}
 HTMLDialogElement.prototype.close=function(){this.open=false;this.dispatchEvent(new Event('close'))}
 const bytes:Blob[]=[]
 Object.defineProperty(window,'showSaveFilePicker',{configurable:true,value:vi.fn(async()=>({createWritable:async()=>({write:async(blob:Blob)=>bytes.push(blob),close:async()=>{},abort:async()=>{}})}))})
 const pkg={format:'cognisphere.public.v4',nodes:[{id:'1',name:'Sky',kind:'星系',parent:''}],resources:[],routes:[],attachments:[],relations:[],tags:[{id:'t1',node:'1',name:'Allowed alias'}]}
 const choice={id:tag.id,nodeId:'planet',revision:2,name:'Allowed alias'}
 const mock=vi.fn(async(url:string,init?:RequestInit)=>{
  if(url.endsWith('/catalog'))return Response.json({workspaceId:scope.workspaceId,profileInstanceId:scope.profileInstanceId,resources:[],routes:[]})
  if(url.endsWith('/list'))return Response.json({tags:[tag],expectedVersion:'v1'})
  const req=JSON.parse(String(init?.body))
  if(url.endsWith('/confirm-export')){expect(req.tags).toEqual([choice]);return Response.json(pkg)}
  if(url.endsWith('/preview-export')){expect(req.expectedWorkspaceId).toBe(scope.workspaceId);expect(req.tags).toEqual([choice]);return Response.json({workspaceId:scope.workspaceId,profileInstanceId:scope.profileInstanceId,previewToken:'vote',package:pkg,content:JSON.stringify(pkg,null,2),canConfirm:true,items:[{id:'planet',publicId:'1',name:'Sky'}],excluded:{personalNotes:0,aiNotes:0,attachments:0,tagsAvailable:true,tags:null,credentials:true}})}
  return new Response(null,{status:404})
 })
 vi.stubGlobal('fetch',mock);render(<Sharing path={scope.path} token={scope.token} bodies={[{id:'planet',name:'Sky',kind:'星系',parent:'',x:25,y:25,color:'#88ccff'}]} tagExport/>)
 fireEvent.click(screen.getByRole('button',{name:'公开模板'}));await waitFor(()=>expect((screen.getByLabelText('Sky',{exact:true}) as HTMLInputElement).disabled).toBe(false))
 fireEvent.click(screen.getByLabelText('Sky',{exact:true}));fireEvent.change(screen.getByLabelText('读取标签的天体'),{target:{value:'planet'}});fireEvent.click(screen.getByText('读取该天体标签'))
 await screen.findByText('本地名称（不公开）：PRIVATE NAME');fireEvent.change(screen.getByLabelText('公开别名 · PRIVATE NAME'),{target:{value:'Allowed alias'}});fireEvent.click(screen.getByText('加入公开标签'));fireEvent.click(screen.getByText('预览公开内容'))
 const preview=await screen.findByTestId('v2r-public-json');expect(preview.textContent).toBe(JSON.stringify(pkg,null,2));expect(preview.textContent).not.toContain('PRIVATE NAME')
 fireEvent.click(screen.getByText('确认并下载公开模板'));await screen.findByText('已导出确认的公开副本，原工作区未修改。');expect(bytes).toHaveLength(1)
 const text=await new Promise<string>(resolve=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result));reader.readAsText(bytes[0])});expect(text).toBe(JSON.stringify(pkg,null,2))
})
