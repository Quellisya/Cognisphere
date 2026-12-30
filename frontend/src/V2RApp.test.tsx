import { afterEach, expect, test, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { App, type Session } from './App'
import type { Body } from './BodyEditor'

const seen=vi.hoisted(()=>({imports:0}))
vi.mock('./V2RUniverseScene',()=>{
  seen.imports++
  return {default:({bodies,focusId,onClose}:{bodies:Body[],focusId?:string,onClose:()=>void})=>
    <div data-testid="mock-real-scene" data-focus={focusId}><output>{bodies.map(body=>body.id).join(',')}</output>
      <button onClick={onClose}>返回工作台</button></div>}
})
const galaxy:Body={id:'personal-g',name:'本地星系',kind:'星系',parent:'',x:23,y:32,color:'#88ccff'}
const planet:Body={id:'personal-p',name:'本地行星',kind:'天体',celestial:'行星',parent:galaxy.id,x:45,y:67,color:'#ffbb55'}
const session:Session={token:'fixture',workspace:{name:'测试宇宙',path:'C:\\local workspaces\\fixture'},bodies:[galaxy,planet]}
const button=(name:string)=>screen.getByRole('button',{name})
function mockLocal(of?:(url:URL,init:RequestInit|undefined)=>Response|undefined){
  return vi.stubGlobal('fetch',vi.fn(async(address:string,init?:RequestInit)=>{
    const url=new URL(address,'http://localhost')
    const handled=of?.(url,init)
    if(handled) return handled
    if(url.pathname==='/api/v1/notes') return Response.json([])
    if(url.pathname==='/api/v1/structure') return Response.json({aliases:{},links:[],revision:0,history:[]})
    return new Response(null,{status:404})
  }))
}
afterEach(()=>{cleanup();localStorage.clear();vi.unstubAllGlobals()})

test('current entry stays lightweight until explicit 3D, then returns to the same workbench scope',async()=>{
  mockLocal()
  render(<App session={session}/>)
  expect(screen.getByRole('heading',{name:'知识工作台'})).toBeTruthy()
  expect(seen.imports).toBe(0)
  fireEvent.click(button('本地星系 · 星系'))
  expect(screen.getByRole('heading',{name:'本地星系'})).toBeTruthy()
  expect(screen.queryByRole('dialog')).toBeNull()
  fireEvent.click(button('查看三维场景'))
  const scene=await screen.findByTestId('mock-real-scene')
  expect(scene.getAttribute('data-focus')).toBe(galaxy.id)
  expect(scene.textContent).toContain('personal-g,personal-p')
  expect(seen.imports).toBe(1)
  fireEvent.click(button('返回工作台'))
  expect(screen.getByRole('heading',{name:'本地星系'})).toBeTruthy()
  expect(screen.queryByTestId('mock-real-scene')).toBeNull()
})

test('built-in demo and own structure preview are separately read-only and never import demo objects',async()=>{
  const writes:string[]=[]
  mockLocal((url,init)=>{
    if(init?.method && ['PUT','PATCH','DELETE'].includes(init.method)) writes.push(url.pathname)
    return undefined
  })
  render(<App session={session}/>)
  fireEvent.click(button('体验演示宇宙'))
  let scene=await screen.findByTestId('mock-real-scene')
  expect(scene.textContent).toContain('demo-optics')
  expect(scene.textContent).not.toContain('personal-g')
  fireEvent.click(button('退出演示'))
  fireEvent.click(button('管理'))
  fireEvent.click(await screen.findByRole('button',{name:'以当前结构预览'}))
  scene=await screen.findByTestId('mock-real-scene')
  expect(scene.textContent).toContain('personal-g,personal-p')
  expect(scene.textContent).not.toContain('demo-optics')
  fireEvent.click(button('退出演示'))
  // Return to original management first, then the actual workbench macro view.
  fireEvent.click(button('返回工作台'))
  expect(button('本地星系 · 星系')).toBeTruthy()
  expect(screen.queryByRole('button',{name:/光学星系/})).toBeNull()
  expect(writes).toEqual([])
})

test('typed child creation scopes writes to the selected local workspace and preserves the draft on failure',async()=>{
  const writes:Body[][]=[]
  mockLocal((url,init)=>{
    if(url.pathname!=='/api/bodies') return undefined
    expect(url.searchParams.get('path')).toBe(session.workspace?.path)
    expect(new Headers(init?.headers).get('X-Session')).toBe(session.token)
    writes.push(JSON.parse(String(init?.body)))
    return writes.length===1?Response.json({detail:'工作区已切换，请重新打开'},{status:409}):Response.json(writes.at(-1))
  })
  render(<App session={session}/>)
  fireEvent.click(button('本地星系 · 星系'))
  fireEvent.click(button('新建行星'))
  const dialog=screen.getByRole('dialog',{name:'天体编辑器'})
  expect(within(dialog).queryByRole('option',{name:'认知核心'})).toBeNull()
  fireEvent.change(within(dialog).getByLabelText('名称'),{target:{value:'新增行星'}})
  expect(dialog.querySelectorAll('[data-c4-planet-type]')).toHaveLength(6)
  fireEvent.click(within(dialog).getByRole('radio',{name:'冰雪高纬'}))
  expect(writes).toHaveLength(0)
  fireEvent.click(within(dialog).getByRole('button',{name:'保存'}))
  expect((await screen.findByRole('alert')).textContent).toContain('工作区已切换')
  expect((within(dialog).getByLabelText('名称') as HTMLInputElement).value).toBe('新增行星')
  fireEvent.click(within(dialog).getByRole('button',{name:'保存'}))
  expect(await screen.findByRole('button',{name:'新增行星'})).toBeTruthy()
  expect(writes.at(-1)?.at(-1)).toMatchObject({kind:'天体',celestial:'行星',parent:galaxy.id,name:'新增行星',visualType:'polar-ice'})
  expect(writes.at(-1)?.slice(0,2)).toEqual(session.bodies)
})
