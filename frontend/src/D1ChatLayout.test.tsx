import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { Chat } from './Chat'
import type { GuideSettings } from './GuideClient'

const profile:GuideSettings={mode:'skip',model:'',endpoint:'http://127.0.0.1:11434/v1',address:'',
  configured:false,persistent:true,connection:'untested',nativeTools:'untested',revision:1}

function renderGuide(visible=true,settingsRequest=0,workspaceIdentity='profile-1'){
  return <aside data-panel-kind="guide" className="v2r-panel" hidden={!visible}>
    <Chat path="C:/layout-test" token="fixture" workspaceIdentity={workspaceIdentity} scopedGuide guideVisible={visible} settingsRequest={settingsRequest}
      locate={()=>{}} onOpenJournal={()=>{}} onOpenSuggestions={()=>{}}/>
  </aside>
}

function mockWorkspace(){
  const fetch=vi.fn(async(input:string)=>{
    const route=new URL(input,'http://localhost').pathname
    if(route.endsWith('/guide/settings'))return Response.json(profile)
    if(route.endsWith('/journal/drafts/activate'))return Response.json({active:true,legacyAvailable:false})
    if(route.endsWith('/guide/skills'))return Response.json({skills:[],capabilities:[]})
    if(route.endsWith('/api/usage'))return Response.json('')
    return Response.json([])
  })
  vi.stubGlobal('fetch',fetch)
  return fetch
}

afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear()})

test('one composer is outside both scroll panes and preserves its draft and history position through disclosure and return',async()=>{
  const fetch=mockWorkspace()
  const view=render(renderGuide())
  const input=screen.getByRole<HTMLTextAreaElement>('textbox',{name:'消息'})
  const log=screen.getByRole('log',{name:'消息历史'})
  const toggle=screen.getByRole('button',{name:'工具与设置'})
  const send=screen.getByRole('button',{name:'发送'})
  await waitFor(()=>expect(input.disabled).toBe(false))
  expect(screen.getAllByRole('button')).toEqual([toggle,send])
  expect(screen.getAllByRole('textbox')).toEqual([input])
  expect(log.contains(input)).toBe(false)
  expect(toggle.getAttribute('aria-expanded')).toBe('false')

  Object.defineProperties(log,{clientHeight:{value:320},scrollHeight:{value:1200}})
  log.scrollTop=205
  fireEvent.scroll(log)
  input.focus()
  fireEvent.change(input,{target:{value:'未提交的两行消息\n原样返回'}})
  expect(log.scrollTop).toBe(205)

  fireEvent.click(toggle)
  const tools=screen.getByRole('region',{name:'工具与设置'})
  expect(tools.id).toBe(toggle.getAttribute('aria-controls'))
  expect(tools.contains(input)).toBe(false)
  expect(screen.queryByRole('log')).toBeNull()
  expect(within(tools).getByText('资料、权限与预算')).toBeTruthy()
  expect(within(tools).getByText('Skill 工作流')).toBeTruthy()
  expect(within(tools).getByRole('button',{name:'统一任务记录'})).toBeTruthy()
  expect(within(tools).getByRole('button',{name:'记忆与历史'})).toBeTruthy()
  expect(within(tools).getByRole('button',{name:'查看建议'})).toBeTruthy()

  fireEvent.click(within(tools).getByRole('button',{name:'配置 AI'}))
  const service=within(tools).getByRole('region',{name:'AI 服务配置'})
  const serviceMode=within(service).getByRole('button',{name:'本地兼容服务'})
  serviceMode.focus()
  log.scrollTop=0
  fireEvent.keyDown(serviceMode,{key:'Escape'})
  expect(screen.queryByRole('region',{name:'工具与设置'})).toBeNull()
  expect(document.activeElement).toBe(toggle)
  expect(screen.getByRole('log')).toBe(log)
  expect(log.scrollTop).toBe(205)

  view.rerender(renderGuide(false))
  expect(screen.queryByRole('textbox',{name:'消息'})).toBeNull()
  view.rerender(renderGuide())
  expect(screen.getByRole('textbox',{name:'消息'})).toBe(input)
  expect(input.value).toBe('未提交的两行消息\n原样返回')
  expect(fetch.mock.calls.some(([url])=>url.endsWith('/guide/chat'))).toBe(false)
})

test('the drawer tracks a smaller visual viewport and an explicit configuration request reaches its control',async()=>{
  mockWorkspace()
  const visualViewport=Object.assign(new EventTarget(),{scale:1,height:window.innerHeight,offsetTop:0})
  vi.stubGlobal('visualViewport',visualViewport)
  const view=render(renderGuide())
  const panel=view.container.querySelector('aside')!
  await waitFor(()=>expect(panel.style.getPropertyValue('--cg-chat-viewport-height')).toBe('100dvh'))
  visualViewport.height=412
  visualViewport.offsetTop=28
  visualViewport.dispatchEvent(new Event('resize'))
  expect(panel.style.getPropertyValue('--cg-chat-viewport-height')).toBe('412px')
  expect(panel.style.getPropertyValue('--cg-chat-viewport-top')).toBe('28px')

  view.rerender(renderGuide(true,1))
  const configure=await screen.findByRole('button',{name:'配置 AI'})
  expect(document.activeElement).toBe(configure)
  expect(configure.getAttribute('aria-expanded')).toBe('true')
  view.rerender(renderGuide(false,1))
  expect(panel.style.getPropertyValue('--cg-chat-viewport-height')).toBe('')
  expect(panel.style.getPropertyValue('--cg-chat-viewport-top')).toBe('')
})

test('the only composer keeps IME/Enter and offline guard intact; explicit shortcut uses the same guarded send',async()=>{
  const fetch=mockWorkspace()
  render(renderGuide())
  const input=screen.getByRole<HTMLTextAreaElement>('textbox',{name:'消息'})
  const log=screen.getByRole('log',{name:'消息历史'})
  const send=screen.getByRole<HTMLButtonElement>('button',{name:'发送'})
  await waitFor(()=>expect(input.disabled).toBe(false))

  fireEvent.change(input,{target:{value:'请问快速排序如何分区？'}})
  expect(send.disabled).toBe(true)
  fireEvent.keyDown(input,{key:'Enter',ctrlKey:true})
  expect(input.value).toBe('请问快速排序如何分区？')
  expect(within(log).queryByText('请问快速排序如何分区？')).toBeNull()

  fireEvent.change(input,{target:{value:'巡检当前图谱'}})
  expect(send.disabled).toBe(false)
  fireEvent.keyDown(input,{key:'Enter',ctrlKey:true,isComposing:true})
  fireEvent.keyDown(input,{key:'Enter'})
  expect(input.value).toBe('巡检当前图谱')
  expect(within(log).queryByText('巡检当前图谱')).toBeNull()

  fireEvent.keyDown(input,{key:'Enter',ctrlKey:true})
  expect(await within(log).findByText('巡检当前图谱')).toBeTruthy()
  expect(within(log).getByText(/统一建议区查看、暂缓和忽略/)).toBeTruthy()
  expect(input.value).toBe('')
  expect(fetch.mock.calls.some(([url])=>url.endsWith('/guide/chat'))).toBe(false)
})

test('the same on-disk location with a new workspace instance does not show the previous temporary draft or opened tools',async()=>{
  mockWorkspace()
  const view=render(renderGuide())
  const input=screen.getByRole<HTMLTextAreaElement>('textbox',{name:'消息'})
  await waitFor(()=>expect(input.disabled).toBe(false))
  fireEvent.change(input,{target:{value:'上一个工作区的临时输入'}})
  fireEvent.click(screen.getByRole('button',{name:'工具与设置'}))
  expect(screen.getByRole('region',{name:'工具与设置'})).toBeTruthy()
  view.rerender(renderGuide(true,0,'profile-2'))
  expect(screen.queryByRole('region',{name:'工具与设置'})).toBeNull()
  expect(screen.getByRole<HTMLTextAreaElement>('textbox',{name:'消息'}).value).toBe('')
})

test('a guide hosts the actual analysis, planet/domain and approval entrances only behind its one tools disclosure',async()=>{
  const fetch=mockWorkspace(),analysis=vi.fn(),domain=vi.fn(),approval=vi.fn()
  render(<Chat path="C:/layout-test" token="fixture" workspaceIdentity="profile-1" scopedGuide locate={()=>{}}
    onOpenAnalysisHub={analysis} onOpenDomain={domain} onOpenApprovalHub={approval}/>)
  const input=screen.getByRole<HTMLTextAreaElement>('textbox',{name:'消息'})
  await waitFor(()=>expect(input.disabled).toBe(false))
  expect(screen.queryByRole('navigation',{name:'知识工作流'})).toBeNull()
  expect(screen.getAllByRole('textbox')).toEqual([input])
  fireEvent.click(screen.getByRole('button',{name:'工具与设置'}))
  const hub=screen.getByRole('navigation',{name:'知识工作流'})
  expect(screen.getByRole('button',{name:'配置 AI'})).toBeTruthy()
  fireEvent.click(within(hub).getByTestId('v2r-guide-analysis-hub'))
  fireEvent.click(within(hub).getByTestId('v2r-guide-domain-hub'))
  fireEvent.click(within(hub).getByTestId('v2r-guide-approval-hub'))
  expect(analysis).toHaveBeenCalledTimes(1)
  expect(domain).toHaveBeenCalledWith({}) // the C4 hub offers both modes and existing checks; no draft creation
  expect(approval).toHaveBeenCalledTimes(1)
  expect(fetch.mock.calls.some(([url])=>/\/guide\/chat|\/domain\/preview|\/analysis\/start|\/changes\/preview/.test(url))).toBe(false)
  expect(screen.getByRole<HTMLTextAreaElement>('textbox',{name:'消息'})).toBe(input)
})

test('explicit AI global graph prompt opens the real preview route with the unmodified draft, not an immediate model request',async()=>{
 const fetch=mockWorkspace(),open=vi.fn()
 render(<Chat path="C:/layout-test" token="fixture" workspaceIdentity="profile-1" scopedGuide locate={()=>{}} onOpenKnowledgeMap={open}/>)
 const input=screen.getByRole<HTMLTextAreaElement>('textbox',{name:'消息'})
 await waitFor(()=>expect(input.disabled).toBe(false))
 const goal='帮我生成 CSAPP 全局知识图'
 fireEvent.change(input,{target:{value:goal}})
 fireEvent.click(screen.getByRole('button',{name:'发送'}))
 expect(open).toHaveBeenCalledWith({goal})
 expect(input.value).toBe(goal)
 expect(fetch.mock.calls.some(([url])=>url.endsWith('/guide/chat')||url.endsWith('/analysis/start'))).toBe(false)
 fireEvent.click(screen.getByRole('button',{name:'工具与设置'}));fireEvent.click(screen.getByTestId('v2r-guide-knowledge-map'))
 expect(open).toHaveBeenCalledTimes(2)
})
