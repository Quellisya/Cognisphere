import {afterEach, expect, test, vi} from 'vitest'
import {cleanup, fireEvent, render, screen, within} from '@testing-library/react'
import {App} from './App'

afterEach(()=>{cleanup(); localStorage.clear(); vi.unstubAllGlobals()})

test('收起、跳过和测试服务均保留草稿，历史只记录成功的对话',async()=>{
  const requests:unknown[]=[]
  vi.stubGlobal('fetch',async(url:string,init?:RequestInit)=>{
    if(new URL(url,'http://localhost').pathname==='/api/chat'){
      requests.push(JSON.parse(String(init?.body)))
      if(requests.length===3) throw new DOMException('timeout','TimeoutError')
      return Response.json({reply:'从词向量开始'})
    }
    return new Response(null,{status:404})
  })
  render(<App session={{workspace:{name:'A',path:'one'},token:'t'}}/>)
  const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}))
  const input=()=>screen.getByRole('textbox',{name:'消息'}) as HTMLTextAreaElement
  click('AI 向导')
  await screen.findByRole('textbox',{name:'消息'})
  fireEvent.change(input(),{target:{value:'学习注意力'}})
  click('跳过')
  click('收起向导')
  click('AI 向导')
  expect(input().value).toBe('学习注意力')
  click('配置 AI')
  click('本地兼容服务')
  fireEvent.change(screen.getByLabelText('模型名称'),{target:{value:'fixture'}})
  click('测试连接')
  await screen.findByText('连接成功')
  expect(requests).toEqual([{mode:'local',model:'fixture',endpoint:'http://127.0.0.1:11434/v1',prompt:'Reply OK'}])
  expect(input().value).toBe('学习注意力')
  click('发送')
  const log=within(screen.getByRole('log'))
  await log.findByText('从词向量开始')
  fireEvent.change(input(),{target:{value:'然后呢'}})
  click('发送')
  await screen.findByText(/超时/)
  expect(input().value).toBe('然后呢')
  expect(log.getByText('学习注意力')).toBeTruthy()
})

test('管理入口直接打开在线配置，临时密钥过期后提示重新填写',async()=>{
  localStorage.setItem('ai-mode','online')
  vi.stubGlobal('fetch',async(url:string)=>url==='/api/v1/provider'
    ? Response.json({address:'https://example.test',configured:false,persistent:false,custom:false})
    : new Response(null,{status:404}))
  render(<App session={{workspace:{name:'A',path:'one'},token:'t'}}/>)
  fireEvent.click(screen.getByRole('button',{name:'管理'}))
  fireEvent.click(await screen.findByRole('button',{name:'API 配置'}))
  expect(await screen.findByRole('textbox',{name:'模型名称'})).toBeTruthy()
  await screen.findByText(/Docker 重启后请重新配置/)
})
