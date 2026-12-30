import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {V2RWorkbench,type V2RWorkbenchProps} from './V2RWorkbench'
import {canonicalKnownId,knownNoteHref,compactCatalogHref} from './F2KnownNote'
const id='00000000-0000-0000-0000-000000000001', other='00000000-0000-0000-0000-000000000002'
const p:V2RWorkbenchProps={workspace:{name:'Synthetic',path:'E:/synthetic'},workspaceId:'ws',profileInstanceId:'restore-A',token:'session-fixture',bodies:[],compactAvailable:true,
  onCreate:vi.fn(),onEditBody:vi.fn(),onOpenUniverse:vi.fn(),onExploreDemo:vi.fn(),onCloseWorkspace:vi.fn(),onOpenNotes:vi.fn()}
const dto=(noteId=id,body='Current exact record')=>({requestedId:noteId,resolvedId:noteId,plotId:null,snapshotRevision:null,sourceState:'verified-direct',note:{id:noteId,body,source:'Native source',expected_version:'a'.repeat(64)}})
function open(){window.history.replaceState(null,'',knownNoteHref('ws','restore-A',id)!)}
afterEach(()=>{cleanup();vi.unstubAllGlobals();window.history.replaceState(null,'','/')})

test('candidate directory result directly links known stable note, no second index locate, legacy full link only after verified read',async()=>{
  const mock=vi.fn().mockResolvedValueOnce(Response.json({items:[{id:'knowledge',noteId:id,knowledgeId:'knowledge',title:'独立知识',version:'v'}],cursor:null,revision:'r'}))
    .mockResolvedValueOnce(Response.json(dto()))
  vi.stubGlobal('fetch',mock)
  window.history.replaceState(null,'',compactCatalogHref('ws','restore-A'))
  const result=render(<V2RWorkbench {...p}/>)
  fireEvent.change(screen.getByRole('searchbox'),{target:{value:'独立'}});fireEvent.click(screen.getByText('查标题'))
  const href=(await screen.findByRole('link',{name:'独立知识 · 查看记录'})).getAttribute('href')
  expect(href).toBe(knownNoteHref('ws','restore-A',id));expect(mock).toHaveBeenCalledTimes(1)
  window.history.replaceState(null,'',href!);result.rerender(<V2RWorkbench {...p}/>)
  expect(await screen.findByText('Current exact record')).toBeTruthy()
  const [url,request]=mock.mock.calls[1];expect(new URL(url,'http://local').pathname).toBe('/api/v2/workbench/known-note')
  expect(Object.fromEntries(new URL(url,'http://local').searchParams)).toEqual({path:'E:/synthetic',workspaceId:'ws',profileInstanceId:'restore-A',noteId:id})
  expect(request.headers).toEqual({'X-Session':'session-fixture'});expect(request.cache).toBe('no-store');expect(request.method).toBeUndefined()
  expect(screen.getByRole('link',{name:'打开完整档案'}).getAttribute('href')).toBe('/?workspace=ws&note='+id)
  expect(screen.queryByRole('textbox')).toBeNull();expect(mock).toHaveBeenCalledTimes(2)
})
test('candidate direct link denies disabled flag, wrong profile, foreign and duplicate identifiers without any read',()=>{
  const mock=vi.fn();vi.stubGlobal('fetch',mock);open()
  const r=render(<V2RWorkbench {...p} compactAvailable={false}/>);expect(screen.getByText('当前工作区不能打开此轻量记录')).toBeTruthy()
  r.rerender(<V2RWorkbench {...p} profileInstanceId="restore-B"/>);expect(screen.getByText('当前工作区不能打开此轻量记录')).toBeTruthy()
  r.rerender(<V2RWorkbench {...p} workspaceId="foreign"/>);expect(screen.getByText('当前工作区不能打开此轻量记录')).toBeTruthy()
  window.history.replaceState(null,'',knownNoteHref('ws','restore-A',id)+'&knownNote='+other);r.rerender(<V2RWorkbench {...p}/>);expect(screen.getByText('当前工作区不能打开此轻量记录')).toBeTruthy()
  expect(mock).not.toHaveBeenCalled();expect(canonicalKnownId('bad')).toBe(false)
})
test('statuses never show old content, no full archive or implicit fallback until explicit retry proves same ID',async()=>{
  const mock=vi.fn().mockResolvedValueOnce(Response.json(dto())).mockResolvedValueOnce(Response.json({status:'building'},{status:202}))
    .mockResolvedValueOnce(new Response(null,{status:403})).mockResolvedValueOnce(new Response(null,{status:404}))
    .mockResolvedValueOnce(new Response(null,{status:409})).mockResolvedValueOnce(new Response(null,{status:503}))
    .mockResolvedValueOnce(Response.json({...dto(other),requestedId:id})).mockResolvedValueOnce(Response.json(dto(id,'Fresh verified record')))
  vi.stubGlobal('fetch',mock);open();render(<V2RWorkbench {...p}/>)
  await screen.findByText('Current exact record')
  for(const text of ['记录仍在准备，请稍后重新读取。','记录不存在或当前权限不允许查看。','记录不存在或当前权限不允许查看。','工作区、权限或记录已变化。请重新读取。','暂无法核实记录，不显示旧内容。','暂无法核实记录，不显示旧内容。']){
    fireEvent.click(screen.getByRole('button',{name:'重新读取'}))
    await screen.findByText(text);expect(screen.queryByText('Current exact record')).toBeNull();expect(screen.queryByRole('link',{name:'打开完整档案'})).toBeNull()
  }
  fireEvent.click(screen.getByRole('button',{name:'重新读取'}));expect(await screen.findByText('Fresh verified record')).toBeTruthy()
  expect(mock).toHaveBeenCalledTimes(8)
  expect(mock.mock.calls.every(([url])=>new URL(url,'http://local').pathname==='/api/v2/workbench/known-note')).toBe(true)
})
test('late response after scope/token changes cannot be displayed, pending candidate aborts, only latest token can reveal content',async()=>{
  let finish:(v:Response)=>void=()=>{}
  const mock=vi.fn().mockImplementationOnce(()=>new Promise<Response>(resolve=>{finish=resolve})).mockResolvedValueOnce(Response.json(dto(id,'New session record')))
  vi.stubGlobal('fetch',mock);open()
  const r=render(<V2RWorkbench {...p}/>)
  await waitFor(()=>expect(mock).toHaveBeenCalledTimes(1))
  const old=mock.mock.calls[0][1].signal
  r.rerender(<V2RWorkbench {...p} token="new-token"/>)
  expect(old.aborted).toBe(true);expect(await screen.findByText('New session record')).toBeTruthy()
  finish(Response.json(dto(id,'Old leaked record')));await new Promise(resolve=>setTimeout(resolve,0))
  expect(screen.queryByText('Old leaked record')).toBeNull()
  r.rerender(<V2RWorkbench {...p} token="new-token" profileInstanceId="restore-B"/>)
  expect(screen.queryByText('New session record')).toBeNull();expect(screen.getByText('当前工作区不能打开此轻量记录')).toBeTruthy()
})
