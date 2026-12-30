import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,within} from '@testing-library/react'
import {R08ProofPicker,proofPageSize} from './R08ProofPicker'
afterEach(cleanup)
it('只渲染当前页，按真实地块 ID 选取同名项，跨页保留选择，切换快照不残留无效项',()=>{
 const plots=Array.from({length:10000},(_,i)=>({id:'plot-'+i,name:'高速缓存',planetId:'p'+(i%2),sourceMissing:false,noteId:'n'+i,x:i,z:2}))
 const planets=[{id:'p0',name:'山地'},{id:'p1',name:'海洋'}]
 const pick=vi.fn()
 const make=(selected:string,rows=plots)=><R08ProofPicker selected={selected} onSelect={pick} plots={rows} planets={planets}/>
 const {rerender}=render(make(''))
 const options=()=>within(screen.getByRole('combobox')).getAllByRole('option') as HTMLOptionElement[]
 expect(options().length).toBe(proofPageSize+1)
 fireEvent.click(screen.getByRole('button',{name:'下一页地块'}))
 fireEvent.change(screen.getByRole('combobox'),{target:{value:'plot-25'}})
 expect(pick).toHaveBeenCalledWith('plot-25')
 rerender(make('plot-25'))
 fireEvent.click(screen.getByRole('button',{name:'上一页地块'}))
 expect(options().length).toBe(proofPageSize+2)
 expect(options().filter(o=>o.selected).map(o=>o.value)).toEqual(['plot-25'])
 fireEvent.change(screen.getByRole('searchbox'),{target:{value:'海洋'}})
 expect(options().slice(1).every(o=>o.textContent?.includes('海洋'))).toBe(true)
 rerender(make('',[{...plots[25],sourceMissing:true}]))
 expect(options().map(o=>o.value)).toEqual([''])
})