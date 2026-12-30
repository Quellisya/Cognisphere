import {afterEach, expect, test, vi} from 'vitest'
import {cleanup, fireEvent, render, screen, within} from '@testing-library/react'
import {App} from './App'
import type {GuideSettings,GuideState} from './GuideClient'

afterEach(()=>{cleanup(); localStorage.clear(); vi.unstubAllGlobals()})
const initial:GuideSettings={mode:'skip',model:'',endpoint:'http://127.0.0.1:11434/v1',address:'https://example.test/v1',configured:false,persistent:false,connection:'untested',nativeTools:'untested',revision:0}

test('收起、跳过和测试服务均保留草稿，历史只记录成功的对话',async()=>{
  let profile={...initial},state:GuideState={revision:0,prompt:'',suggestions:[]}
  const tests:unknown[]=[],requests:unknown[]=[]
  vi.stubGlobal('fetch',async(url:string,init?:RequestInit)=>{
    const pathname=new URL(url,'http://localhost').pathname,body=init?.body&&JSON.parse(String(init.body))
    if(pathname==='/api/v2/guide/settings'&&init?.method==='PUT'){
      profile={...profile,mode:body.mode,model:body.model??'',endpoint:body.endpoint??profile.endpoint,configured:body.mode!=='skip',revision:Number(profile.revision)+1,connection:'untested'}
      return Response.json(profile)
    }
    if(pathname==='/api/v2/guide/settings')return Response.json(profile)
    if(pathname==='/api/v2/journal/drafts/activate')return Response.json({active:true,legacyAvailable:false})
    if(pathname==='/api/v2/guide/state')return Response.json(state)
    if(pathname==='/api/v2/guide/draft'){state={...state,prompt:body.prompt,revision:Number(state.revision)+1};return Response.json(state)}
    if(pathname==='/api/v2/guide/test'){tests.push(body);profile={...profile,connection:'ok'};return Response.json({kind:'connection',status:'ok',message:'连接成功'})}
    if(pathname==='/api/v2/guide/chat'){
      requests.push(body)
      if(requests.length===2)return new Response(null,{status:504})
      return Response.json({reply:'从词向量开始',replyOrigin:{replyId:'first-reply',receipt:'signed'}})
    }
    if(pathname==='/api/v2/guide/skills')return Response.json({skills:[],capabilities:[]})
    if(pathname==='/api/v2/guide/materials'||pathname==='/api/v1/goals'||pathname==='/api/v1/analogies')return Response.json([])
    return new Response(null,{status:404})
  })
  render(<App session={{workspace:{name:'A',path:'one'},token:'t'}}/>)
  const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}))
  const input=()=>screen.getByRole('textbox',{name:'消息'}) as HTMLTextAreaElement
  click('AI 向导')
  await screen.findByRole('textbox',{name:'消息'})
  click('工具与设置')
  await screen.findByText('临时内存草稿 · 不写入磁盘')
  fireEvent.change(input(),{target:{value:'学习注意力'}})
  click('配置 AI');click('跳过 / 仅离线');click('保存配置')
  await screen.findByText('已保存离线模式，不调用模型。')
  click('收起向导');click('AI 向导')
  expect(input().value).toBe('学习注意力')
  click('本地兼容服务')
  fireEvent.change(screen.getByLabelText('模型名称'),{target:{value:'fixture'}})
  click('保存配置')
  await screen.findByText('已保存配置。请显式测试连接。')
  click('测试连接')
  await screen.findByText('连接成功')
  expect(tests).toEqual([{path:'one',kind:'connection'}]);expect(requests).toHaveLength(0)
  expect(input().value).toBe('学习注意力')
  click('发送')
  const log=within(await screen.findByRole('log'))
  await log.findByText('从词向量开始')
  expect(requests[0]).toMatchObject({path:'one',prompt:'学习注意力',memories:[]})
  fireEvent.change(input(),{target:{value:'然后呢'}})
  click('发送')
  await screen.findByText(/超时/)
  expect(input().value).toBe('然后呢')
  expect(log.getByText('学习注意力')).toBeTruthy();expect(log.queryByText('然后呢')).toBeNull()
})

test('管理入口直接打开在线配置，临时密钥过期后提示重新填写',async()=>{
  const operations:{path:string;method:string;body?:unknown}[]=[]
  let profile:GuideSettings={...initial,mode:'online',model:'fixture',configured:false}
  vi.stubGlobal('fetch',async(url:string,init?:RequestInit)=>{
    const pathname=new URL(url,'http://localhost').pathname
    const method=init?.method??'GET',body=init?.body?JSON.parse(String(init.body)):undefined
    operations.push({path:pathname,method,body})
    if(pathname==='/api/v2/guide/settings'&&method==='PUT'){
      profile={...profile,configured:true,revision:1}
      return Response.json(profile)
    }
    if(pathname==='/api/v2/guide/settings')return Response.json(profile)
    if(pathname==='/api/v2/guide/state')return Response.json({revision:0,prompt:'',suggestions:[]})
    if(pathname==='/api/v2/guide/skills')return Response.json({skills:[],capabilities:[]})
    return new Response(null,{status:404})
  })
  render(<App session={{workspace:{name:'A',path:'one'},token:'t'}}/>)
  fireEvent.click(screen.getByRole('button',{name:'管理'}))
  fireEvent.click(await screen.findByRole('button',{name:'授权中心 · API 配置'}))
  expect(await screen.findByRole('textbox',{name:'模型名称'})).toBeTruthy()
  await screen.findByText(/密钥仅在本次服务运行期间有效/)
  const key=screen.getByLabelText('API 密钥') as HTMLInputElement
  expect(key.type).toBe('password');expect(key.value).toBe('');expect(key.placeholder).toBe('输入密钥')
  expect(screen.queryByRole('button',{name:'测试连接'})).toBeNull()
  const save=screen.getByRole('button',{name:'保存配置'}) as HTMLButtonElement
  expect(save.disabled).toBe(true)
  fireEvent.change(key,{target:{value:'synthetic-expired-key-replacement'}})
  expect(save.disabled).toBe(false)
  expect(operations.filter(x=>x.path==='/api/v2/guide/settings'&&x.method==='PUT')).toHaveLength(0)
  fireEvent.click(save)
  await screen.findByText('已保存配置。请显式测试连接。')
  expect(operations.filter(x=>x.path==='/api/v2/guide/settings'&&x.method==='PUT')).toEqual([
    {path:'/api/v2/guide/settings',method:'PUT',body:{path:'one',mode:'online',expectedRevision:0,model:'fixture',address:initial.address,key:'synthetic-expired-key-replacement'}}
  ])
  expect(key.value).toBe('')
  expect(key.placeholder).toBe('已配置，留空保留原密钥')
  expect((await screen.findByRole('button',{name:'测试连接'}) as HTMLButtonElement).disabled).toBe(true)
  expect(operations.filter(x=>['/api/v2/guide/chat','/api/v2/guide/test','/api/v1/provider'].includes(x.path))).toHaveLength(0)
})
