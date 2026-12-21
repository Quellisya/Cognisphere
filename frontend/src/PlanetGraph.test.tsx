import {afterEach, expect, test, vi} from 'vitest'
import {cleanup, fireEvent, render, screen} from '@testing-library/react'
import {PlanetGraph} from './PlanetGraph'

afterEach(()=>{cleanup();vi.unstubAllGlobals()})

test('从天体展开投影，选中对比边并按身份阅读同名知识，再返回',async()=>{
  const notes = ['机器','心理'].map(id=>({id,body:'注意\n'+id+'定义',source:id+'资料'}))
  const edges = [{id:'p',node:'机器',target:'ai',kind:'投影'},{id:'c',node:'机器',target:'心理',kind:'对比'}]
  vi.stubGlobal('fetch',async(url:string)=>{
    const params = new URL(url,'http://127.0.0.1:9064').searchParams
    const entityId = params.get('entityId')!
    if(entityId==='机器' && params.get('projectionId')!=='p') return new Response(null,{status:404})
    return Response.json({entityId,notes,bodies:[{id:'ai',name:'智能'}],evidence:[],
      links:edges.filter(e=>[e.node,e.target].includes(entityId))})
  })
  render(<PlanetGraph path="fixture" root="ai" onTarget={vi.fn()} onClose={vi.fn()}/>)
  fireEvent.click(await screen.findByRole('button',{name:'注意'}))
  expect(await screen.findByText('机器定义')).toBeTruthy()
  fireEvent.click(screen.getByRole('button',{name:/对比/}))
  expect(screen.getAllByRole('button',{pressed:true})).toHaveLength(3)
  fireEvent.click(screen.getAllByRole('button',{name:'注意'}).at(-1)!)
  expect(await screen.findByText('心理定义')).toBeTruthy()
  expect(screen.getByText(/掌握状态 · 未知/)).toBeTruthy()
  fireEvent.click(screen.getByText('返回上一节点'))
  expect(await screen.findByText('机器定义')).toBeTruthy()
})
