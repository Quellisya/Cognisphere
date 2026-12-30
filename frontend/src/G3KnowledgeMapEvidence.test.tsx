import {cleanup,fireEvent,render,screen,within} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import {G3KnowledgeMapView} from './G3KnowledgeMapView'
import type {KnowledgeMapGraph} from './G3KnowledgeMapClient'
afterEach(cleanup)
test('candidate analogy shows its own mapping, source and limit without importing either node',()=>{
 const basis={taskId:'t',version:1,modelSuggested:true as const,source:'节点来源',reason:'节点说明',uncertainty:'节点未核验'}
 const graph:KnowledgeMapGraph={id:'g',goal:'缓存',galaxyIds:['s'],version:1,history:[],nodes:[{...basis,id:'a',title:'高速缓存'},{...basis,id:'b',title:'近手工具台'}],edges:[{...basis,id:'e',sourceId:'a',targetId:'b',kind:'类比',source:'合成对照',reason:'常用对象就近放置，减少往返',uncertainty:'工具台没有自动替换策略'}]}
 const choose=vi.fn(),focus=vi.fn()
 render(<G3KnowledgeMapView graph={graph} selectedIds={[]} focusIds={[]} onToggleSelected={choose} onToggleFocus={focus}/>)
 fireEvent.click(screen.getByRole('button',{name:'拓展节点 · 高速缓存'}))
 const details=screen.getByText('候选关系（1）').closest('details')!
 fireEvent.click(within(details).getByText('候选关系（1）'))
 for(const value of ['高速缓存 · 类比 · 近手工具台','关系理由','常用对象就近放置，减少往返','合成对照','边界与不确定性','工具台没有自动替换策略']) expect(within(details).getByText(value)).toBeTruthy()
 expect(choose).not.toHaveBeenCalled();expect(focus).not.toHaveBeenCalled()
})
