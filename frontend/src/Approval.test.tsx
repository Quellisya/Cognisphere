import {expect, test, vi} from 'vitest'
import {render, fireEvent, screen} from '@testing-library/react'
import {Approval, type Operation} from './Approval'

test('review preserves required parents and sends only confirmed choices', async () => {
  const operations:Operation[] = ['AI','ML','NLP'].map((name,index)=>({
    action:'新建', reason:'入门', body:{name,id:name,parent:index?'AI':'',kind:'星系',x:5,y:5,color:'#88ccff'}
  }))
  const request = vi.fn(async (_url:string, _options:RequestInit) =>
    Response.json({revision:{},bodies:[],history:[],focusId:'AI'}))
  vi.stubGlobal('fetch',request)
  try {
    const applied = vi.fn()
    render(<Approval path="fixture" token="token" proposalId="plan" version={1}
      operations={operations} onApplied={applied} onCancel={vi.fn()}/>)
    const first = await screen.findByRole('checkbox',{name:/AI/})
    fireEvent.click(first)
    const submit = screen.getByRole('button',{name:'确认采用'})
    expect((submit as HTMLButtonElement).disabled).toBe(true)
    expect(request.mock.calls).toHaveLength(1)
    fireEvent.click(first)
    fireEvent.click(screen.getByRole('checkbox',{name:/NLP/}))
    fireEvent.click(submit)
    fireEvent.click(submit)
    await vi.waitFor(()=>expect(applied).toHaveBeenCalledWith([], 'AI'))
    const posts = request.mock.calls.filter(([url,opt])=>url==='/api/v2/changes' && opt.method==='POST')
    expect(posts).toHaveLength(1)
    expect(JSON.parse(String(posts[0][1].body)).selected).toEqual(['AI','ML'])
  } finally { vi.unstubAllGlobals() }
})
