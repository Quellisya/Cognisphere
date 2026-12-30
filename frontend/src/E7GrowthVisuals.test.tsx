import {afterEach,expect,test} from 'vitest'
import {cleanup,render,screen} from '@testing-library/react'
import {displayAmount,exactAudit,GrowthBar,ContributionBars,ratioPercent,subtractAmounts} from './E7GrowthVisuals'
import {rewardBasis,type E7Exact,type E7SourceSummary} from './E7GrowthClient'
const q=(numerator:string|number,denominator:string|number=1):E7Exact=>({numerator,denominator})
afterEach(cleanup)
test('presentation rounds long and recurring exact values without altering the authoritative value',()=>{
 const raw=q('14893929944511823','10000000000000000')
 expect(displayAmount(raw)).toBe('1.49')
 expect(displayAmount(q(206,3))).toBe('68.67')
 expect(displayAmount(q(1,7200),'missing',3600n)).toBe('0.5')
 expect(displayAmount(q(1,100000))).toBe('<0.01')
 expect(displayAmount(q(0))).toBe('0')
 expect(displayAmount(null)).toBe('待配置或待记录')
 expect(exactAudit(raw)).toBe('14893929944511823/10000000000000000')
})
test('approved target ratios clamp visual length but do not overwrite displayed values',()=>{
 const target=subtractAmounts(q(20),q(5)),remaining=q(9)
 expect(ratioPercent(subtractAmounts(target,remaining),target)).toBe(40)
 expect(ratioPercent(q(0),q(5))).toBe(0)
 expect(ratioPercent(q(6),q(5))).toBe(100)
 expect(ratioPercent(q(6),null)).toBeNull()
 expect(ratioPercent(q(6),q(0))).toBeNull()
 render(<><GrowthBar label="繁荣" value={q(206,3)} unit="%"/><GrowthBar label="未配置" value={q(2)} target={null}/></>)
 expect(screen.getByText('68.67%')).toBeTruthy()
 expect(screen.getByRole('progressbar',{name:'繁荣'}).getAttribute('value')).toBe('68.66')
 expect(screen.queryByRole('progressbar',{name:'未配置'})).toBeNull()
})
test('contribution chart renders actual counts, including recorded zero, and no invented pending counts',()=>{
 const summary:E7SourceSummary={eligibleNew:7,eligibleHistorical:0,byKind:{E:{basis:rewardBasis.E,count:2,rawExact:q(2)},M:{basis:rewardBasis.M,count:4,rawExact:q(6)},R:{basis:rewardBasis.R,count:0,rawExact:q(0)},C:{basis:rewardBasis.C,count:1,rawExact:q(1)}},pendingCount:1,pending:[],fingerprint:'actual'}
 const {rerender}=render(<ContributionBars summary={summary}/>)
 expect(screen.getByRole('progressbar',{name:'有效探索'}).getAttribute('value')).toBe('2')
 expect(screen.getByRole('progressbar',{name:'合格复习保持'}).getAttribute('value')).toBe('0')
 expect(screen.getByRole('progressbar',{name:'独立学习核验'}).getAttribute('value')).toBe('4')
 rerender(<ContributionBars summary={null}/>)
 expect(screen.queryAllByRole('progressbar')).toHaveLength(0)
 expect(screen.getByText('本期贡献尚不可计算。')).toBeTruthy()
})
