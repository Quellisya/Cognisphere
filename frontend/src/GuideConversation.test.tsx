import { afterEach, expect, test, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { Chat } from './Chat'

afterEach(()=>{ cleanup(); localStorage.clear(); vi.unstubAllGlobals() })
function windowFor(chat:()=>Promise<Response>) {
  localStorage.setItem('ai-mode','local')
  localStorage.setItem('ai-model','fixture')
  vi.stubGlobal('fetch',(url:string)=>new URL(url,'http://localhost').pathname==='/api/chat'?chat():Promise.resolve(Response.json([])))
  return render(<Chat path="A" token="fixture" locate={()=>{}}/>)
}
function send(text:string) {
  fireEvent.change(screen.getByLabelText('消息'),{target:{value:text}})
  fireEvent.click(screen.getByText('发送'))
}
function plan(branches:string[]) {
  return Response.json({reply:JSON.stringify({name:'人工智能',discussion:'仅基础',branches})})
}
test('普通发送只替换第二项并保留其他选择',async()=>{
  const replies=[plan(['数学','算法','数据']),plan(['意外','模型','改写'])]
  windowFor(async()=>replies.shift()!)
  send('我想学人工智能，从注意力机制开始')
  fireEvent.click(await screen.findByText('自定义'))
  fireEvent.click(screen.getByLabelText('数据'))
  send('把刚才第二项换掉')
  expect((await screen.findByLabelText('模型') as HTMLInputElement).checked).toBe(true)
  expect((screen.getByLabelText('数据') as HTMLInputElement).checked).toBe(false)
  expect(screen.getByLabelText('数学')).toBeTruthy()
})
test('歧义记录先澄清，补充领域后再请求结构',async()=>{
  const service=vi.fn(async()=>Response.json({reply:JSON.stringify({path:['人工智能','注意力'],children:['Query']})}))
  windowFor(service)
  send('记一下注意')
  expect(screen.getByText(/心理学.*机器学习/)).toBeTruthy()
  expect(service).not.toHaveBeenCalled()
  send('是 Transformer 里的')
  expect(await screen.findByRole('heading',{name:/结构预览/})).toBeTruthy()
})

test('取消后保留草稿，切换工作区后旧响应不可见',async()=>{
  let release!:(response:Response)=>void
  const view=windowFor(()=>new Promise(resolve=>{ release=resolve }))
  send('我想学数学')
  fireEvent.click(screen.getByText('取消发送'))
  expect((screen.getByLabelText('消息') as HTMLTextAreaElement).value).toBe('我想学数学')
  view.rerender(<Chat path="B" token="fixture" locate={()=>{}}/>)
  release(plan(['旧内容']))
  expect((screen.getByLabelText('消息') as HTMLTextAreaElement).value).toBe('')
  expect(screen.queryByText('旧内容')).toBeNull()
})
test.each([Response.json({reply:'bad'}),new Response(null,{status:504})])('失败时保留可重试草稿',async response=>{
  windowFor(async()=>response)
  send('创建数学星系')
  expect(await screen.findByText(/重试/)).toBeTruthy()
  expect((screen.getByLabelText('消息') as HTMLTextAreaElement).value).toBe('创建数学星系')
})
test('切换工作区主动中止未完成的发送',async()=>{
  let signal:AbortSignal|undefined
  const view=windowFor(async()=>plan(['旧内容']))
  vi.stubGlobal('fetch',(url:string,options:RequestInit)=>{
    if(new URL(url,'http://localhost').pathname!=='/api/chat') return Promise.resolve(Response.json([]))
    signal=options.signal!
    return new Promise(()=>{})
  })
  send('创建数学星系')
  view.rerender(<Chat path="B" token="fixture" locate={()=>{}}/>)
  expect(signal?.aborted).toBe(true)
  expect(screen.queryByText('旧内容')).toBeNull()
})
test('普通指代追问携带本会话的上一条问题',async()=>{
  windowFor(async()=>Response.json({reply:'第一轮'}))
  send('什么是向量？')
  await screen.findByText('第一轮')
  let prompt=''
  vi.stubGlobal('fetch',async(url:string,options:RequestInit)=>{
    if(new URL(url,'http://localhost').pathname!=='/api/chat') return Response.json([])
    prompt=JSON.parse(String(options.body)).prompt
    return Response.json({reply:'第二轮'})
  })
  send('它有什么用途？')
  await screen.findByText('第二轮')
  expect(prompt).toContain('什么是向量？')
})
