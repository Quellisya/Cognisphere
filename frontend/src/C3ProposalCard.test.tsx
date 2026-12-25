// @vitest-environment jsdom
import { cleanup,fireEvent,render,screen } from '@testing-library/react'
import {afterEach,describe,it,expect,vi} from 'vitest'
import {C3ProposalCard} from './C3ProposalCard'
afterEach(cleanup)
const items=[{id:'parent',group:'天体',title:'计算机系统',action:'新增'},{id:'child',group:'知识',title:'高速缓存',action:'迁移',before:'待整理',after:'计算机系统',dependencies:['parent'],evidence:[{id:'primary',label:'课后实验',origin:'本人操作记录',independent:true},{id:'other',label:'同一实验转引',origin:'本人操作记录',independent:false}]}]
describe('C3 proposal diff',()=>{
 it('uses real selection, before/after, dependencies and explicit independent provenance',()=>{const toggle=vi.fn();render(<C3ProposalCard title="调整候选" phase="candidate" items={items} selected={['child']} onToggle={toggle}/>); expect(screen.getByText('2 项变更 · 已选 1 项')).toBeTruthy();expect(screen.getByText('依赖：计算机系统（未选）')).toBeTruthy();expect(screen.getByText('待整理')).toBeTruthy();expect(screen.getByText(/非独立依据/)).toBeTruthy();fireEvent.click(screen.getByRole('checkbox',{name:'新增 计算机系统（天体）'}));expect(toggle).toHaveBeenCalledWith('parent')})
 it('keeps stale preview visible without permitting changes',()=>{const toggle=vi.fn();render(<C3ProposalCard title="调整候选" phase="expired" items={items} selected={['parent']} onToggle={toggle} notice="重新预览后再提交"/>);expect(screen.getByRole('status').textContent).toBe('重新预览后再提交');expect((screen.getByRole('checkbox',{name:'新增 计算机系统（天体）'}) as HTMLInputElement).disabled).toBe(true)})
})
