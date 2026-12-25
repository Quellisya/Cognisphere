// @vitest-environment jsdom
import {describe,it,expect,vi,afterEach} from 'vitest'
import {render,fireEvent,screen,waitFor,cleanup} from '@testing-library/react'
import {V2RSkillEditor} from './V2RSkillEditor'
const builtin={id:'builtin:domain',name:'课程建域',version:1,builtin:true,instructions:'先查已有星球，再准备候选',capabilities:['inspect_scope','create_planet']}
const caps=[{id:'inspect_scope',name:'查找当前范围',confirmation:'none',availableInC1:true},{id:'create_planet',name:'创建星球',confirmation:'required',availableInC1:false}]
const response=(data:unknown,status=200)=>new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json'}})
afterEach(()=>{cleanup();vi.restoreAllMocks();vi.unstubAllGlobals()})
describe('C1 declarative private Skill editor',()=>{
 it('loads selected definition only, immutable builtin, explicit private copy save/version and draft-only invocation',async()=>{
  let privateSkill:typeof builtin|undefined
  const calls:{url:string,method:string,body?:any}[]=[]
  const fetcher=vi.fn(async(input:any,init?:RequestInit)=>{
   const url=String(input),method=init?.method??'GET',body=init?.body?JSON.parse(String(init.body)):undefined
   calls.push({url,method,body})
   if(method==='GET'&&url.includes('/skills?'))return response({skills:[builtin,...(privateSkill?[privateSkill]:[])],capabilities:caps})
   if(method==='GET'&&url.includes('/skills/builtin'))return response(builtin)
   if(method==='POST'&&url.endsWith('/copy')){privateSkill={...builtin,id:'private:s1',builtin:false,name:body.name};return response(privateSkill)}
   if(method==='PUT'&&url.includes('private')){privateSkill={...privateSkill!,instructions:body.instructions,capabilities:body.capabilities,version:2};return response(privateSkill)}
   return response({detail:'unexpected'},400)
  })
  vi.stubGlobal('fetch',fetcher)
  const invoke=vi.fn()
  render(<V2RSkillEditor path="test-root" token="session" onInvoke={invoke}/>)
  fireEvent.click(await screen.findByRole('button',{name:/课程建域/}))
  expect(await screen.findByTestId('v2r-skill-definition')).toBeTruthy()
  expect(screen.queryByRole('button',{name:'编辑私有 Skill'})).toBeNull()
  fireEvent.click(screen.getByRole('button',{name:'复制为私有 Skill'}))
  expect(calls.filter(x=>x.method!=='GET')).toEqual([])
  fireEvent.change(screen.getByLabelText('名称'),{target:{value:'我的课程'}})
  fireEvent.click(screen.getByRole('button',{name:'确认复制并编辑'}))
  await screen.findByRole('heading',{name:'编辑私有 Skill'})
  fireEvent.change(screen.getByLabelText('自然语言说明'),{target:{value:'只检查现有知识，不创建星球'}})
  fireEvent.click(screen.getByRole('checkbox',{name:/create_planet/}))
  fireEvent.click(screen.getByRole('button',{name:'保存私有 Skill'}))
  await screen.findByText('私有 Skill 已保存。')
  expect(calls.filter(x=>x.method!=='GET').map(x=>x.body)).toEqual([
   {path:'test-root',sourceId:'builtin:domain',name:'我的课程'},
   {path:'test-root',name:'我的课程',instructions:'只检查现有知识，不创建星球',capabilities:['inspect_scope'],expectedVersion:1}
  ])
  fireEvent.click(screen.getByTestId('v2r-skill-invoke'))
  expect(invoke).toHaveBeenCalledWith('@Skill private:s1 ',{id:'private:s1',version:2,capabilities:['inspect_scope']})
  expect(calls.filter(x=>x.method!=='GET').length).toBe(2)
 })
 it('reports rejected edit/copy and does not execute or hide failed state',async()=>{
  const fetcher=vi.fn(async(input:any,init?:RequestInit)=>{
   const url=String(input)
   if(url.includes('/skills?'))return response({skills:[builtin],capabilities:caps})
   if(url.includes('/skills/builtin'))return response(builtin)
   return response({detail:'同名 Skill 已存在'},409)
  })
  vi.stubGlobal('fetch',fetcher)
  const invoke=vi.fn();render(<V2RSkillEditor path="local" token="session" onInvoke={invoke}/>)
  fireEvent.click(await screen.findByRole('button',{name:/课程建域/}))
  fireEvent.click(await screen.findByRole('button',{name:'复制为私有 Skill'}))
  fireEvent.click(screen.getByRole('button',{name:'确认复制并编辑'}))
  await waitFor(()=>expect(screen.getByRole('alert').textContent).toContain('同名 Skill 已存在'))
  expect(screen.getByTestId('v2r-skill-form')).toBeTruthy();expect(invoke).not.toHaveBeenCalled()
 })
})

