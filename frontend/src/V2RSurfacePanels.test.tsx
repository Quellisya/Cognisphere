import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,within} from '@testing-library/react'
import {MovePlotDialog,SurfaceNoteActions} from './V2RSurfacePanels'
import type {Body} from './BodyEditor'
import type {KnowledgePlot,SurfaceView} from './V2RSurfaceClient'

const galaxy:Body={id:'g',name:'Computer Systems',kind:'星系',parent:'',x:20,y:30,color:'#88ccff'}
const planet:Body={...galaxy,id:'p',name:'CSAPP',kind:'天体',celestial:'行星',parent:'g'}
const plot:KnowledgePlot={id:'plot:k1',knowledgeId:'k1',noteId:'n',sourceNoteId:'n',noteIds:['n','reference'],
  planetId:'p',regionId:'r',cityId:'c',districtId:'d',x:40,z:-100,name:'Cache',status:'pending',stage:0,sourceMissing:false,
  recipe:{version:1,artRevision:2,seed:20,archetype:'arcade',style:'jade'}}
const view=(plots:KnowledgePlot[]):SurfaceView=>({planetId:'p',revision:2,plots,links:[],unplaced:[]})
afterEach(()=>{cleanup();vi.unstubAllGlobals()})

test('formal placement is a scoped explicit preview and confirmation, not an effect of opening a note',async()=>{
  const calls:{url:URL;init?:RequestInit;body?:unknown}[]=[]
  vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
    const url=new URL(input,'http://127.0.0.1');calls.push({url,init,body:init?.body&&JSON.parse(String(init.body))})
    if(url.pathname.endsWith('/surface'))return Response.json(view([]))
    if(url.pathname.endsWith('/place-preview'))return Response.json({previewToken:'first',revision:1,before:null,after:plot,willLink:true})
    if(url.pathname.endsWith('/place'))return Response.json(view([plot]))
    return new Response(null,{status:404})
  }))
  const locate=vi.fn(),changed=vi.fn()
  render(<SurfaceNoteActions workspacePath="C:/personal" token="token" bodies={[galaxy,planet]}
    note={{id:'n',title:'Cache'}} initialPlanetId="p" relatedNotes={[{id:'n',title:'Cache'},{id:'reference',title:'Source'}]}
    onLocate={locate} onChanged={changed}/>)
  expect(calls).toHaveLength(0)
  fireEvent.click(screen.getByRole('button',{name:'查看所属地块'}))
  await screen.findByText('该星球未收录此笔记对应的知识地块。')
  expect(calls[0].url.searchParams.get('path')).toBe('C:/personal')
  expect(calls[0].init?.method).toBeUndefined()
  fireEvent.click(screen.getByRole('button',{name:'预览收录知识'}))
  await screen.findByRole('button',{name:'确认收录知识'})
  expect(calls[1].body).toMatchObject({path:'C:/personal',planetId:'p',noteId:'n'})
  fireEvent.click(screen.getByRole('button',{name:'取消预览'}))
  expect(calls).toHaveLength(2)
  fireEvent.click(screen.getByRole('button',{name:'预览收录知识'}))
  fireEvent.click(await screen.findByRole('button',{name:'确认收录知识'}))
  const link=await screen.findByRole('button',{name:'定位地块 · Cache'})
  expect(calls.at(-1)?.body).toMatchObject({path:'C:/personal',noteId:'n',previewToken:'first'})
  expect(new Headers(calls.at(-1)?.init?.headers).get('X-Session')).toBe('token')
  expect(changed).toHaveBeenCalledTimes(1)
  fireEvent.click(link)
  expect(locate).toHaveBeenCalledWith('p','plot:k1')
})

test('manual move cannot save until the actual preview token and keeps the original plot identity',async()=>{
  const calls:unknown[]=[]
  const moved={...plot,x:80,z:-120}
  vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
    calls.push(JSON.parse(String(init?.body)))
    if(input.endsWith('move-preview'))return Response.json({previewToken:'move-token',revision:2,before:plot,after:moved})
    return Response.json(view([moved]))
  }))
  const saved=vi.fn(),close=vi.fn()
  render(<MovePlotDialog workspacePath="C:/personal" token="session" plot={plot} onSaved={saved} onClose={close}/>)
  const dialog=screen.getByRole('dialog',{name:'调整知识地块'})
  expect(within(dialog).queryByRole('button',{name:'确认移动'})).toBeNull()
  fireEvent.change(within(dialog).getByLabelText('横向位置 X (m)'),{target:{value:'80'}})
  fireEvent.change(within(dialog).getByLabelText('纵向位置 Z (m)'),{target:{value:'-120'}})
  fireEvent.click(within(dialog).getByRole('button',{name:'预览移动'}))
  const confirm=await within(dialog).findByRole('button',{name:'确认移动'})
  expect(saved).not.toHaveBeenCalled()
  fireEvent.click(confirm)
  await vi.waitFor(()=>expect(saved).toHaveBeenCalledWith(view([moved])))
  expect(calls).toEqual([{path:'C:/personal',planetId:'p',plotId:'plot:k1',x:80,z:-120},
    {path:'C:/personal',planetId:'p',plotId:'plot:k1',x:80,z:-120,previewToken:'move-token'}])
  expect(plot.x).toBe(40)
})


test('appearance is a separate scoped preview and token-confirm preserving identity, position and verification',async()=>{
  const calls:{url:string,body:unknown}[]=[]
  const updated:KnowledgePlot={...plot,scale:1.2,recipe:{...plot.recipe,style:'copper'}}
  vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
    calls.push({url:input,body:JSON.parse(String(init?.body))})
    if(input.endsWith('appearance-preview'))return Response.json({previewToken:'appearance-token',revision:2,before:{...plot,scale:1},after:updated})
    if(input.endsWith('appearance'))return Response.json(view([updated]))
    return new Response(null,{status:404})
  }))
  const saved=vi.fn(),close=vi.fn()
  render(<MovePlotDialog workspacePath="C:/personal" token="session" plot={plot} onSaved={saved} onClose={close}/>)
  const dialog=screen.getByRole('dialog',{name:'调整知识地块'})
  fireEvent.click(within(dialog).getByText('外观调整（可选）'))
  const style=within(dialog).getByLabelText('外观风格'),scale=within(dialog).getByLabelText('建筑比例')
  const preview=within(dialog).getByRole('button',{name:'预览外观'}) as HTMLButtonElement
  expect(preview.disabled).toBe(true)
  fireEvent.change(style,{target:{value:'copper'}})
  fireEvent.change(scale,{target:{value:'1.21'}})
  expect(preview.disabled).toBe(true)
  fireEvent.click(preview)
  expect(calls).toHaveLength(0)
  fireEvent.change(scale,{target:{value:'1.2'}})
  fireEvent.click(preview)
  await within(dialog).findByRole('button',{name:'确认外观'})
  expect(within(dialog).getByText('原外观：青玉 · 1 倍')).toBeTruthy()
  expect(within(dialog).getByText('新外观：铜金 · 1.2 倍')).toBeTruthy()
  expect(saved).not.toHaveBeenCalled()
  fireEvent.click(within(dialog).getByRole('button',{name:'取消预览'}))
  expect(within(dialog).queryByRole('button',{name:'确认外观'})).toBeNull()
  expect(calls).toHaveLength(1)
  fireEvent.click(preview)
  await within(dialog).findByRole('button',{name:'确认外观'})
  fireEvent.change(scale,{target:{value:'1.1'}})
  expect(within(dialog).queryByRole('button',{name:'确认外观'})).toBeNull()
  fireEvent.change(scale,{target:{value:'1.2'}})
  fireEvent.click(preview)
  fireEvent.click(await within(dialog).findByRole('button',{name:'确认外观'}))
  await vi.waitFor(()=>expect(saved).toHaveBeenCalledWith(view([updated])))
  const body={path:'C:/personal',planetId:'p',plotId:'plot:k1',style:'copper',scale:1.2}
  expect(calls).toEqual([
    {url:'/api/v2/surface/appearance-preview',body},
    {url:'/api/v2/surface/appearance-preview',body},
    {url:'/api/v2/surface/appearance-preview',body},
    {url:'/api/v2/surface/appearance',body:{...body,previewToken:'appearance-token'}}])
  expect(updated).toMatchObject({id:plot.id,knowledgeId:plot.knowledgeId,x:plot.x,z:plot.z,status:'pending',stage:0,recipe:{seed:plot.recipe.seed}})
  expect(plot.recipe.style).toBe('jade')
})
