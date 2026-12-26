import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {ConstructionAction,GrowthEvent,HomeBoards,RecentLearning,type LearningOverview,useLearningOverview} from './G3HomeOverview'
import type {NavigationSnapshot} from './V2RNavigationClient'
import type {KnowledgePlot} from './V2RSurfaceClient'
const data:LearningOverview={workspaceId:'one',asOf:'2026-12-26T08:00:00Z',growth:{knowledge:2,plots:2,districts:1,pending:1,construction:1,uncertain:0,missingIndependentUnlocks:1,completionThreshold:null,townThreshold:null,resourceBalance:null,recentVerifiedEvidence:[{taskId:'learn',knowledgeId:'other',plotId:'plot-other',name:'虚拟内存',planetId:'planet',confirmedAt:'2026-12-25T09:00:00Z'}],recordedStageEvents:null},learning:{recentDays:7,recentWindowStart:'2026-12-19T08:00:00Z',verificationAnswers:3,independentPassedAnswers:2,reviewEvents:4,independentCorrectReviews:3,activeTaskCount:1,completedVerifiedTaskCount:1,reviewDueCount:2,overdueReviewCount:1,upcomingReviewCount:5,dailyPlan:{total:3,done:1,due:2,overdue:0,minutesDue:30},recentContributionEvents:4,dueReviews:[{id:'due1',knowledgeId:'k',plotId:'plot-k',scope:'CSAPP 缓存',dimension:'理解',standard:'说明局部性',due:'2026-12-24',overdue:true,action:'open-review'}]},target:{plotId:'plot-k',knowledgeId:'k',noteId:'n',name:'高速缓存',planetId:'planet',state:'pending',requiredIndependentTaskCount:1,qualifiedTaskCount:0,remainingIndependentTasks:1,verificationTasks:[{id:'task-k',scope:'缓存任务',criterionCount:2,qualifiedCriteria:1,remainingCriteria:1,missingCriteria:[{dimension:'实践',standard:'分析实际命中率'}],currentQuestionPending:false}],nextAction:'open-verification'},prosperity:{verifiedKnowledge:1,totalKnowledge:2,verifiedShare:.5,officialScore:null,knowledgeRowsTotal:2,knowledgeRows:[{knowledgeId:'k',plotId:'plot-k',noteId:'n',name:'高速缓存',planetId:'planet',state:'pending',qualifiedTaskCount:0,remainingCriteria:1,taskId:'task-k',nextDueAt:'2026-12-24',overdue:true,review:{knownUnits:1,due:1,overdue:1,latestReviewAt:'2026-12-22',nextDueAt:'2026-12-24'},officialScore:null},{knowledgeId:'other',plotId:'plot-other',noteId:'other-note',name:'虚拟内存',planetId:'planet',state:'unlocked',qualifiedTaskCount:1,remainingCriteria:null,taskId:null,nextDueAt:null,overdue:null,review:{knownUnits:0,due:0,overdue:0,latestReviewAt:null,nextDueAt:null},officialScore:null}]}}
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
test('learning cards show true recent and due data; proof CTA retains exact stable identity; no invented score',()=>{
 const onReview=vi.fn(),onBrowse=vi.fn(),onOpenVerification=vi.fn(),onTarget=vi.fn(),summary={state:'ready',data} as const
 const {container}=render(<><RecentLearning summary={summary} onReview={onReview}/><ConstructionAction summary={summary} onOpenVerification={onOpenVerification} onReview={onReview}/><HomeBoards summary={summary} onReview={onReview} onBrowse={onBrowse} onTarget={onTarget}/></>)
 expect(screen.getAllByText('虚拟内存')).toHaveLength(2);expect(container.querySelectorAll('[data-g3-prosperity-knowledge]')).toHaveLength(2);const row=container.querySelector('[data-g3-prosperity-knowledge=k]') as HTMLElement;expect(row.textContent).toContain('繁荣度：未接入');expect(row.textContent).toContain('逾期');fireEvent.click(within(row).getByRole('button',{name:'查看建设进度'}));expect(onTarget).toHaveBeenCalledWith('plot-k');expect(container.querySelector('[data-g3-prosperity-knowledge=other]')?.textContent).toContain('无已记录复习计划');expect(screen.getByText('实践 · 分析实际命中率')).toBeTruthy();fireEvent.click(screen.getByRole('button',{name:'提交证明 / 继续核验'}));expect(onOpenVerification).toHaveBeenCalledWith({plotId:'plot-k',knowledgeId:'k',noteId:'n',taskId:'task-k'});expect(screen.getByText('CSAPP 缓存')).toBeTruthy();expect(screen.getByText('50%')).toBeTruthy();expect(screen.getByText(/正式评分规则尚未接入/)).toBeTruthy();expect(container.querySelector('canvas')).toBeNull();fireEvent.click(within(container.querySelector('[data-g3-review-board]') as HTMLElement).getByRole('button',{name:/打开复习/}));expect(onReview).toHaveBeenCalledTimes(1)
})
test('loading or denied scope never displays old values or action',()=>{
 const onReview=vi.fn();const {container}=render(<><RecentLearning summary={{state:'unavailable'}} onReview={onReview}/><ConstructionAction summary={{state:'unavailable'}} onReview={onReview}/><HomeBoards summary={{state:'unavailable'}} onReview={onReview} onBrowse={vi.fn()}/></>);expect(container.querySelectorAll('[data-g3-source=unavailable]')).toHaveLength(4);expect(screen.queryByText('50%')).toBeNull();expect(screen.queryByRole('button',{name:'提交证明 / 继续核验'})).toBeNull();expect(screen.getAllByText(/学习记录暂不可用/)).toHaveLength(4)
})
test('real in-session verification unlock only triggers one skippable event; legacy historic snapshot and workspace switch do not',()=>{
 const p={id:'p',name:'缓存',status:'pending',stage:0,sourceMissing:false,evidenceTaskIds:[]} as unknown as KnowledgePlot
 const nav=(plot:KnowledgePlot)=>({plots:[plot]}) as NavigationSnapshot
 const confirmed={...p,status:'unlocked',stage:1,evidenceTaskIds:['actual']} as KnowledgePlot
 const {rerender}=render(<GrowthEvent workspaceKey="one" navigation={nav(confirmed)}/>);expect(screen.queryByText('跳过演出')).toBeNull();rerender(<GrowthEvent workspaceKey="one" navigation={nav(p)}/>);rerender(<GrowthEvent workspaceKey="one" navigation={nav(confirmed)}/>);expect(screen.getByText('建设已解锁 · 缓存')).toBeTruthy();fireEvent.click(screen.getByRole('button',{name:'跳过演出'}));expect(screen.queryByText('跳过演出')).toBeNull();rerender(<GrowthEvent workspaceKey="two" navigation={nav(confirmed)}/>);expect(screen.queryByText('跳过演出')).toBeNull()
})
test('learning-overview read is scoped, plot exact and late response cannot reappear after switching workspace',async()=>{
 let late:((value:Response)=>void)|undefined;const api=vi.fn((input:string,init:RequestInit)=>{const url=new URL(input,'http://localhost');expect(init.method).toBeUndefined();if(url.searchParams.get('path')==='one')return new Promise<Response>(resolve=>{late=resolve});return Promise.resolve(Response.json({...data,workspaceId:'two',target:{...data.target!,plotId:'bad'}}))});vi.stubGlobal('fetch',api)
 function View({path,id}:{path:string;id:string}){const {summary}=useLearningOverview(path,path,id);return <ConstructionAction summary={summary} onReview={vi.fn()}/>}
 const {rerender}=render(<View path="one" id="plot-k"/>);rerender(<View path="two" id="other"/>);await waitFor(()=>expect(screen.getByText(/学习记录暂不可用/)).toBeTruthy());late?.(Response.json(data));await waitFor(()=>expect(screen.queryByText('高速缓存')).toBeNull());expect(new URL(api.mock.calls[1][0],'http://localhost').searchParams.get('plotId')).toBe('other')
})
test('actual higher stage prompts a single skippable update and correction cancels stale animation',()=>{
 const p={id:'p',name:'缓存',status:'unlocked',stage:1,sourceMissing:false,evidenceTaskIds:['accepted'],stageRuleVersion:'stage:1'} as unknown as KnowledgePlot
 const nav=(plot:KnowledgePlot)=>({plots:[plot]}) as NavigationSnapshot
 const {rerender}=render(<GrowthEvent workspaceKey="one" navigation={nav(p)}/>)
 const stage3={...p,stage:3 as const}
 rerender(<GrowthEvent workspaceKey="one" navigation={nav(stage3)}/>)
 expect(screen.getByText('建设阶段更新 · 缓存')).toBeTruthy()
 expect(screen.getByText(/阶段 1 → 3/)).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'跳过演出'}))
 rerender(<GrowthEvent workspaceKey="one" navigation={nav(stage3)}/>)
 expect(screen.queryByText('跳过演出')).toBeNull()
 rerender(<GrowthEvent workspaceKey="one" navigation={nav({...stage3,stage:4})}/>)
 expect(screen.getByText(/阶段 3 → 4/)).toBeTruthy()
 rerender(<GrowthEvent workspaceKey="one" navigation={nav({...p,status:'pending',stage:0,evidenceTaskIds:[],historicalStage:4})}/>)
 expect(screen.queryByText('跳过演出')).toBeNull()
})
test('modern mastery replaces the old proxy score but keeps real review board',()=>{
 const {container}=render(<HomeBoards summary={{state:'ready',data}} onReview={vi.fn()} onBrowse={vi.fn()} mastery={<section data-testid="actual-master">正式掌握 90%</section>}/>)
 expect(screen.getByTestId('actual-master')).toBeTruthy()
 expect(container.querySelector('[data-g3-prosperity]')).toBeNull()
 expect(container.querySelector('[data-g3-review-board]')).toBeTruthy()
})
