import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import {E7GrowthPlayback} from './E7GrowthPlayback'
import {E5StageEvents} from './E5MasteryPresentation'
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
const e={kind:'building-stage',id:'stage-event-4',title:'虚拟内存',at:'2026-12-27T10:00:00Z',before:2,after:3,plotId:'plot-1',planetId:'planet-1',knowledgeId:'k1'}
test('E7 opens focused read-only ceremony; real plot is preserved; no webgl by default',()=>{
 vi.stubGlobal('matchMedia',()=>({matches:true}));const locate=vi.fn();render(<E7GrowthPlayback events={[e]} actions={{onLocate:locate}}/>);fireEvent.click(screen.getByRole('button',{name:'回放实际成长'}));const dlg=screen.getByRole('dialog');expect(dlg.textContent).toContain('扩建设施');expect(dlg.textContent).toContain('阶段 2 → 3');expect(dlg.textContent).toContain('无关联收益记录');expect(dlg.querySelector('canvas')).toBe(null);fireEvent.click(screen.getByRole('button',{name:'查看实际地块'}));expect(locate).toHaveBeenCalledWith({knowledgeId:'k1',plotId:'plot-1',planetId:'planet-1'});expect(screen.queryByRole('dialog')).toBe(null)
})
test('E5 correction never presents an upgrade and Escape dismisses',()=>{render(<E5StageEvents rows={[]} events={[{...e,before:3,after:2}]}/>);fireEvent.click(screen.getByRole('button',{name:'查看实际阶段变化'}));expect(screen.getByRole('dialog').textContent).toContain('建设状态修订');fireEvent.keyDown(screen.getByRole('dialog'),{key:'Escape'});expect(screen.queryByRole('dialog')).toBe(null)})
test('wallet event shows only its actual event income and has no 3d-building entry',()=>{vi.stubGlobal('matchMedia',()=>({matches:true}));render(<E7GrowthPlayback events={[{kind:'convert',id:'mint-1',at:e.at,resourceIncome:{numerator:3,denominator:2}}]}/>);fireEvent.click(screen.getByRole('button',{name:'回放实际成长'}));expect(screen.getByRole('dialog').textContent).toContain('1.5 晶元');expect(screen.queryByRole('button',{name:'三维装配'})).toBe(null)})
