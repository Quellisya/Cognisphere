import {afterEach, expect, test, vi} from 'vitest'
import {cleanup, fireEvent, render, screen, within} from '@testing-library/react'
import {Notes} from './Notes'

afterEach(() => {cleanup(); vi.unstubAllGlobals(); sessionStorage.clear()})

test('双投影共享核验记录与复习单元，重新打开按原笔记导入日志', async () => {
  HTMLDialogElement.prototype.showModal = function(){this.open=true}
  HTMLDialogElement.prototype.close = function(){this.open=false}
  const bodies = ['ai','math'].map(id => ({id, name:id, kind:'星系' as const, parent:'', x:1,y:2,color:'#88ccff'}))
  const links = bodies.map(({id}) => ({id:'p'+id, node:'note', target:id, kind:'投影'}))
  vi.stubGlobal('fetch', async (url:string) => {
    const {pathname, searchParams} = new URL(url,'http://127.0.0.1:9060')
    if (pathname.endsWith('/notes')) return Response.json([{id:'note',body:'注意',source:'fixture'}])
    if (pathname.endsWith('/structure')) return Response.json({links,revision:2,aliases:{},history:[]})
    if (pathname.endsWith('/neighborhood') && searchParams.get('entityId')==='note' &&
        links.some(l => l.id===searchParams.get('projectionId')))
      return Response.json({evidence:[{id:'task',evidence:'权重归一化',verification:{history:[{passed:true}]}}],reviews:[{id:'unit'}]})
    if (pathname.includes('/resources/')) return Response.json({items:[]})
    return Response.json([])
  })
  for(const body of bodies) {
    render(<Notes workspacePath="space" bodies={bodies} token="test" sky={null} renderGrowth={()=>{}}
      choose={()=>{}} locate={()=>{}} related={{current:()=>[]}} />)
    fireEvent.change(screen.getByLabelText('按星系筛选'),{target:{value:body.id}})
    fireEvent.click(await within(screen.getByLabelText('笔记列表')).findByRole('button'))
    expect(await screen.findByText('权重归一化')).toBeTruthy()
    expect(screen.getByText('通过 1 次 · 复习单元 1 个')).toBeTruthy()
    fireEvent.click(screen.getByRole('button',{name:'关闭'}))
    fireEvent.click(screen.getByRole('button',{name:'提交成果'}))
    fireEvent.change(screen.getByLabelText('从日志导入'),{target:{value:'note'}})
    expect((screen.getByLabelText('关联天体') as HTMLSelectElement).value).toBe('note')
    cleanup()
  }
})
