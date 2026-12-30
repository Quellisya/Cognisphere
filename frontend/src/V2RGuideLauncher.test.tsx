import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import {V2RGuideLauncher} from './V2RGuideLauncher'
import type {D2Suggestion} from './D2MaintenanceClient'

const suggestion=(id:string,kind:string,revision=1):D2Suggestion=>({id,kind,revision,status:'pending',claim:'本机待检查',conditions:'当前工作区',endpoints:[],evidence:[],blocking:[],canPreview:false})
const page=(items:D2Suggestion[])=>Response.json({items,total:items.length,nextCursor:null})
afterEach(()=>{cleanup();vi.unstubAllGlobals()})

test('closed guide is a single lightweight launcher; no hidden model or maintenance call if no warning destination is provided',()=>{
 const open=vi.fn(),fetch=vi.fn();vi.stubGlobal('fetch',fetch)
 const view=render(<V2RGuideLauncher path="C:/sandbox" token="fixture" onOpen={open}/>)
 const button=screen.getByRole('button',{name:'AI 向导'})
 expect(screen.getAllByRole('button')).toEqual([button])
 expect(button.querySelector('image')?.getAttribute('href')).toBe('/d2-guide/guide-icon.svg')
 expect(button.querySelector('canvas')).toBeNull()
 fireEvent.click(button);expect(open).toHaveBeenCalledTimes(1)
 expect(fetch).not.toHaveBeenCalled()
 view.rerender(<V2RGuideLauncher path="C:/sandbox" token="fixture" onOpen={open} open/>)
 expect(screen.queryByRole('button',{name:'AI 向导'})).toBeNull()
})

test('floating warning exposes only an actual current issue and its shared id; dismiss is local and does not mutate suggestions',async()=>{
 const warning=vi.fn(),open=vi.fn()
 const fetch=vi.fn(async(url:string,options:RequestInit)=>{
  const body=JSON.parse(String(options.body))
  expect(url).toBe('/api/v2/maintenance/suggestions/query')
  expect(body.path).toBe('C:/sandbox');expect(body.status).toBe('pending')
  return page(body.kind==='evidence-review'?[suggestion('evidence-issue','evidence-review',4)]:[suggestion('not-a-problem','cross-domain-reference')])
 });vi.stubGlobal('fetch',fetch)
 render(<V2RGuideLauncher path="C:/sandbox" token="fixture" workspaceIdentity="scope-a" onOpen={open} onOpenWarning={warning}/>)
 const alert=await screen.findByLabelText('向导警示')
 expect(alert.getAttribute('data-suggestion-id')).toBe('evidence-issue')
 expect(alert.getAttribute('data-suggestion-revision')).toBe('4')
 fireEvent.click(within(alert).getByRole('button',{name:/有知识依据待复核/}))
 expect(warning).toHaveBeenCalledWith({suggestionId:'evidence-issue',tab:'suggestions'})
 fireEvent.click(within(alert).getByRole('button',{name:'暂时关闭此警示（保留建议）'}))
 expect(screen.queryByLabelText('向导警示')).toBeNull()
 expect(open).not.toHaveBeenCalled()
 expect(fetch).toHaveBeenCalledTimes(2)
})

test('candidate-only results and inactive workspace never show an issue or query hidden launcher',async()=>{
 const fetch=vi.fn(async()=>page([suggestion('candidate','cross-domain-reference')]));vi.stubGlobal('fetch',fetch)
 const open=vi.fn(),warn=vi.fn()
 const view=render(<V2RGuideLauncher path="C:/sandbox" token="fixture" onOpen={open} onOpenWarning={warn} visible={false}/>)
 expect(fetch).not.toHaveBeenCalled()
 expect(screen.queryByRole('button',{name:'AI 向导'})).toBeNull()
 view.rerender(<V2RGuideLauncher path="C:/sandbox" token="fixture" onOpen={open} onOpenWarning={warn}/>)
 await waitFor(()=>expect(fetch).toHaveBeenCalledTimes(2))
 expect(screen.queryByLabelText('向导警示')).toBeNull()
 expect(warn).not.toHaveBeenCalled()
})
