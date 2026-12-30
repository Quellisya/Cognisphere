import {DisplayContext,translateInterfaceText} from './Display'
import { afterEach, expect, test, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import type { Body } from './BodyEditor'
import { V2RWorkbench, type V2RWorkbenchProps } from './V2RWorkbench'
import {GrowthSummary,localDay,summarizeGrowth,summarizeToday} from './V2RWorkbenchOverview'
import type {LearningOverview} from './G3HomeOverview'
import type {KnowledgePlot} from './V2RSurfaceClient'
import {rewardBasis} from './E7GrowthClient'

const workspace = {name:'我的工作台',path:'C:\\隔离测试\\个人宇宙'}
const body = (id: string, name: string, parent = '', kind: Body['kind'] = '天体'):Body =>
  ({id, name, parent, kind, x:25, y:50, color:'#88ccff'})

function props(patch: Partial<V2RWorkbenchProps> = {}): V2RWorkbenchProps {
  return {workspace, token:'isolated-session', bodies:[], onCreate:vi.fn(), onEditBody:vi.fn(),
    onOpenUniverse:vi.fn(), onExploreDemo:vi.fn(), onCloseWorkspace:vi.fn(),
    onOpenNotes:vi.fn(), onOpenToday:vi.fn(), onOpenGraph:vi.fn(), ...patch}
}


const learningSummary:LearningOverview={workspaceId:'private-test',asOf:'2026-12-26T00:00:00Z',growth:{knowledge:0,plots:0,districts:0,pending:0,construction:0,uncertain:0,missingIndependentUnlocks:0,completionThreshold:null,townThreshold:null,resourceBalance:null},learning:{recentDays:7,recentWindowStart:'2026-12-19T00:00:00Z',verificationAnswers:0,independentPassedAnswers:0,reviewEvents:0,independentCorrectReviews:0,activeTaskCount:0,completedVerifiedTaskCount:0,reviewDueCount:0,overdueReviewCount:0,upcomingReviewCount:0,dailyPlan:{total:0,done:0,due:0,overdue:0,minutesDue:0},recentContributionEvents:0,dueReviews:[]},target:null,prosperity:{verifiedKnowledge:0,totalKnowledge:0,verifiedShare:null,officialScore:null}}
const openKnowledge=()=>fireEvent.click(screen.getByRole('tab',{name:'知识库'}))

function workspaceApi(
  notes: {id: string, body: string, source: string}[] = [],
  structure = {aliases:{},links:[] as {node:string,target:string,kind:string}[]},
) {
  return vi.fn(async (input: string | URL, init?: RequestInit) => {
    const url = new URL(input, 'http://127.0.0.1:8787')
    if (url.searchParams.get('path') !== workspace.path || init?.method) throw Error('unscoped or mutable request')
    if (url.pathname === '/api/v1/notes') return Response.json(notes)
    if(url.pathname.startsWith('/api/v2/library/note/')){const id=decodeURIComponent(url.pathname.split('/').at(-1)??'');const found=notes.find(note=>note.id===id);return found?Response.json({note:{...found,expected_version:'v1'},resolvedId:id,references:[],attachments:[],versions:[],strict:false,agentReadable:true,shareEligible:false,galaxyIds:[],planetIds:[]}):new Response(null,{status:404})}
    if (url.pathname === '/api/v1/structure') return Response.json(structure)
    if (url.pathname === '/api/v2/surface/navigation') return Response.json({workspaceId:'private-test',revision:1,planets:[],plots:[],references:[],links:[],routes:[]})
    if (url.pathname === '/api/v2/learning-overview') return Response.json({...learningSummary,localNoteCount:notes.filter(n=>!Object.hasOwn(structure.aliases,n.id)).length})
    if (url.pathname === '/api/v1/planner') return Response.json({tasks:[]})
    if (url.pathname === '/api/v1/goals') return Response.json([])
    if (url.pathname === '/api/v2/learning/reviews') return Response.json({workspaceId:'private-test',profileInstanceId:null,units:[],due:[],future:[],goals:[],regions:[],trust:[],policy:{revision:0,budgetMinutes:12,scopes:{}},provider:{mode:'skip',model:'',nativeTools:'untested'},cliProviders:[]})
    throw Error('unexpected endpoint ' + url.pathname)
  })
}

const click = (name: string) => fireEvent.click(screen.getByRole('button', {name}))
const entry = (name: string) => screen.getByRole('button', {name})

afterEach(() => {cleanup(); vi.unstubAllGlobals()})

test('empty workspace loads scoped notes, overview and tasks only; creation and 3D are explicit', async () => {
  const api = workspaceApi()
  const p = props()
  vi.stubGlobal('fetch',api)
  const {container} = render(<V2RWorkbench {...p}/>)
  await screen.findByText('本区间没有核验与复习事件。可从今天的任务或复习开始。')
  expect(screen.getByRole('heading',{name:'知识工作台'})).toBeTruthy()
  expect(screen.getByRole('tab',{name:'认知核心'})).toBeTruthy()
  expect(container.querySelector('canvas, [data-management-star-id], [data-note-id]')).toBeNull()
  expect(api.mock.calls).toHaveLength(3)
  expect(api.mock.calls.map(([url])=>new URL(url,'http://localhost').pathname)).not.toContain('/api/v1/notes')
  expect(api.mock.calls.map(([url])=>new URL(url,'http://localhost').pathname)).not.toContain('/api/v1/structure')
  expect(p.onOpenUniverse).not.toHaveBeenCalled()
  expect(container.querySelector('[data-v2r-first-create]')).toBe(entry('新建星系'))
  expect(screen.getAllByRole('button',{name:'新建星系'})).toHaveLength(1)
  click('新建星系')
  click('捕获想法')
  click('查看三维宇宙')
  expect(p.onCreate).toHaveBeenCalledWith('星系','')
  expect(p.onOpenNotes).toHaveBeenCalledWith({create:true})
  expect(p.onOpenUniverse).toHaveBeenCalledTimes(1)
})

test('existing hierarchy enters the stable single-star galaxy then planet and satellite; back uses history', async () => {
  vi.stubGlobal('fetch',workspaceApi())
  const galaxy = body('g','计算机系统','','星系'), planet = body('a','CSAPP','g')
  const moon = body('m','Cache Lab','a'), other = body('b','操作系统','g')
  const p = props({bodies:[galaxy,planet,moon,other]})
  const {container,rerender} = render(<V2RWorkbench {...p}/>)
  expect(container.querySelector('[data-v2r-first-create]')).toBeNull()
  expect(screen.getAllByRole('button',{name:'新建星系'})).toHaveLength(1)
  fireEvent.click(screen.getByRole('button',{name:'计算机系统 · 星系'}))
  expect(container.querySelectorAll('[data-management-star-id]')).toHaveLength(1)
  expect(container.querySelector('[data-management-star-id]')?.getAttribute('data-management-star-id')).toBe('management-star:g')
  expect(entry('管理恒星').getAttribute('aria-expanded')).toBe('false')
  expect(container.querySelector('[data-management-star-detail]')).toBeNull()
  click('管理恒星')
  expect(entry('管理恒星').getAttribute('aria-expanded')).toBe('true')
  const details = container.querySelector('[data-management-star-detail]')!
  expect(details.querySelectorAll('dd').length).toBe(3)
  expect([...details.querySelectorAll('dd')].map(item => item.textContent)).toEqual(['计算机系统','2','1'])
  click('管理恒星')
  expect(container.querySelector('[data-management-star-detail]')).toBeNull()
  expect(p.onOpenUniverse).not.toHaveBeenCalled()
  click('新建行星')
  expect(p.onCreate).toHaveBeenCalledWith('行星','g')
  click('CSAPP')
  expect(screen.getByRole('heading',{name:'CSAPP'})).toBeTruthy()
  click('添加卫星')
  expect(p.onCreate).toHaveBeenCalledWith('卫星','a')
  click('查看三维场景')
  expect(p.onOpenUniverse).toHaveBeenCalledWith('a')
  click('Cache Lab')
  expect(screen.queryByRole('button',{name:'添加卫星'})).toBeNull()
  click('返回上一级')
  expect(screen.getByRole('heading',{name:'CSAPP'})).toBeTruthy()
  rerender(<V2RWorkbench {...p} initialBodyId="b" locateRevision={1}/>)
  await screen.findByRole('heading',{name:'操作系统'})
  click('返回上一级')
  expect(screen.getByRole('heading',{name:'CSAPP'})).toBeTruthy()
})

test('alias and duplicate projections open the same original, in-place reading never enters 3D', async () => {
  const records = [
    {id:'n',body:'# Cache\n只展示原文 <script>不能创建标签</script>',source:'笔记 A'},
    {id:'alias',body:'高速缓存的旧术语',source:'旧名'},
    {id:'other',body:'# 其他知识\n暂存',source:''},
  ]
  const api = workspaceApi(records,{aliases:{alias:'n'},links:[
    {node:'n',target:'p',kind:'投影'}, {node:'n',target:'g',kind:'投影'},
  ]})
  vi.stubGlobal('fetch',api)
  const p = props({bodies:[body('g','计算机','','星系'),body('p','CSAPP','g')]})
  const {container} = render(<V2RWorkbench {...p}/>)
  openKnowledge()
  await screen.findByRole('button',{name:'Cache'})
  click('计算机')
  expect(screen.getAllByRole('button',{name:'Cache'})).toHaveLength(1)
  expect(screen.queryByRole('button',{name:'其他知识'})).toBeNull()
  const box = screen.getByRole('searchbox')
  fireEvent.change(box,{target:{value:'旧术语'}})
  const match = await screen.findByRole('button',{name:'Cache'})
  fireEvent.click(match)
  const article = screen.getByRole('article',{name:'Cache'})
  expect(article.getAttribute('data-entity-id')).toBe('n')
  fireEvent.click(await within(article).findByRole('button',{name:'查看原文'}))
  expect(article.querySelector('[data-note-markdown-original]')?.textContent).toBe(records[0].body)
  expect(article.querySelector('script')).toBeNull()
  expect(container.querySelector('canvas')).toBeNull()
  expect(p.onOpenUniverse).not.toHaveBeenCalled()
  click('编辑笔记')
  expect(p.onOpenNotes).toHaveBeenCalledWith({noteId:'n',bodyId:'g'})
  click('返回笔记列表')
  expect(document.activeElement).toBe(match)
  expect((box as HTMLInputElement).value).toBe('旧术语')
})

test('summary reads lightweight actual due count; executing review opens the unified scoped E6 queue', async () => {
  const api = workspaceApi()
  vi.stubGlobal('fetch',api)
  const {container} = render(<V2RWorkbench {...props()}/>)
  await screen.findByText('本区间没有核验与复习事件。可从今天的任务或复习开始。')
  expect(api.mock.calls).toHaveLength(3)
  expect(api.mock.calls.map(([url])=>new URL(url,'http://localhost').pathname)).not.toContain('/api/v1/notes')
  expect(api.mock.calls.map(([url])=>new URL(url,'http://localhost').pathname)).not.toContain('/api/v1/structure')
  click('今日复习')
  expect(screen.getByRole('heading',{name:'复习评估'})).toBeTruthy()
  await screen.findByText('实际到期单元')
  expect(api.mock.calls.map(([url])=>new URL(url,'http://localhost').pathname)).toEqual(expect.arrayContaining([
    '/api/v2/learning/reviews','/api/v1/planner','/api/v2/surface/navigation',
  ]))
  expect(api.mock.calls.filter(([url])=>new URL(url,'http://localhost').pathname==='/api/v1/echoes')).toHaveLength(0)
  expect(api.mock.calls.filter(([url])=>new URL(url,'http://localhost').pathname==='/api/v2/learning/reviews')).toHaveLength(1)
  expect(container.querySelector('canvas')).toBeNull()
  click('返回知识工作台')
  expect(document.activeElement).toBe(entry('今日复习'))
})

test('scope changes discard prior note data; errors are not reported as zero and can be retried', async () => {
  const path2 = 'C:\\隔离测试\\另一个宇宙'
  let available = false
  vi.stubGlobal('fetch',vi.fn(async (input: string) => {
    const url = new URL(input,'http://127.0.0.1:8787')
    const isSecond = url.searchParams.get('path') === path2
    if (isSecond && !available) return new Response(null,{status:409})
    return url.pathname.endsWith('/notes') ? Response.json(isSecond ? [] : [{id:'n',body:'唯一笔记',source:''}])
      : Response.json({aliases:{},links:[]})
  }))
  const p = props()
  const {rerender} = render(<V2RWorkbench {...p}/>)
  openKnowledge()
  await screen.findByRole('button',{name:'唯一笔记'})
  rerender(<V2RWorkbench {...p} workspace={{name:'另一个宇宙',path:path2}}/>)
  expect(screen.queryByRole('button',{name:'唯一笔记'})).toBeNull()
  openKnowledge()
  await screen.findByRole('alert')
  expect(screen.queryByText('尚无笔记')).toBeNull()
  available = true
  click('重试读取笔记')
  await screen.findByText('尚无笔记')
  expect(screen.queryByRole('alert')).toBeNull()
})

test('only one page of celestial and note rows is rendered at a time', async () => {
  const notes = Array.from({length:73},(_,i)=>({id:'n'+i,body:'笔记 '+i,source:''}))
  const bodies = Array.from({length:65},(_,i)=>body('g'+i,'星系 '+i,'','星系'))
  vi.stubGlobal('fetch',workspaceApi(notes))
  const {container} = render(<V2RWorkbench {...props({bodies})}/>)
  openKnowledge()
  await waitFor(()=>expect(container.querySelectorAll('[data-note-id]')).toHaveLength(24))
  expect(container.querySelectorAll('[data-celestial-id]')).toHaveLength(24)
  const notePage = within(screen.getByRole('navigation',{name:'笔记分页'}))
  fireEvent.click(notePage.getByRole('button',{name:'下一页'}))
  expect(screen.getByRole('button',{name:'笔记 24'})).toBeTruthy()
  expect(screen.queryByRole('button',{name:'笔记 0'})).toBeNull()
})


const plot=(id:string,knowledgeId:string,planetId:string,status:'pending'|'unlocked',extras:Partial<KnowledgePlot>={}):KnowledgePlot=>({
  id,knowledgeId,planetId,noteId:'note:'+knowledgeId,sourceNoteId:'note:'+knowledgeId,noteIds:['note:'+knowledgeId,'shared-reference'],
  regionId:'r',cityId:'c',districtId:'d',name:knowledgeId,x:1,z:-2,status,stage:status==='pending'?0:1,sourceMissing:false,
  recipe:{version:1,artRevision:2,seed:1,archetype:'arcade',style:'jade'},...extras,
})

test('actual scoped macro map, canonical growth states, and next tasks do not invent completed events',async()=>{
  const g=body('g','计算机','','星系'),p=body('p','CSAPP','g'),g2=body('g2','数学','','星系'),p2=body('p2','代数','g2')
  const plots=[plot('k1','cache','p','pending'),plot('k2','memory','p','unlocked'),plot('k3','algebra','p2','unlocked'),plot('k4','missing','p2','unlocked',{sourceMissing:true})]
  const base=workspaceApi([{id:'n',body:'# Cache',source:'个人笔记'}])
  const api=vi.fn(async(input:string|URL,init?:RequestInit)=>{
    const url=new URL(input,'http://localhost')
    expect(url.searchParams.get('path')).toBe(workspace.path);expect(init?.method??'GET').toBe('GET')
    const identity={workspaceId:'private-test',profileInstanceId:null},asOf='2026-12-26T00:00:00Z',scopeId=url.searchParams.get('scopeId')??'universe'
    const zero={status:'unconfigured',value:null,exact:null,components:[],reason:'繁荣度尚未确认'}
    if(url.pathname==='/api/v2/civilization/overview')return Response.json({...identity,scopeId,asOf,rule:null,
      metrics:{collected:3,completedBuildings:null,pendingBuildings:1,constructionBuildings:2,historicalBuildings:0,upgradedBuildings:null,districtCount:2,sourceMissingCount:1,practiceCount:0,retentionCount:0,confirmedRelationCount:0,weightedMastery:null},
      knowledge:[],stageRuleVersion:null,town:{status:'unconfigured',currentStage:null,nextStage:null,remaining:[],reason:'未批准'},prosperity:zero,settlements:[],sourceSummary:{eligibleNew:0,eligibleHistorical:0,byKind:Object.fromEntries(Object.entries(rewardBasis).map(([key,basis])=>[key,{basis,count:0,rawExact:{numerator:0,denominator:1}}])),pendingCount:0,pending:[],fingerprint:'fixture'},events:[]})
    if(url.pathname==='/api/v2/civilization/economy')return Response.json({...identity,status:'unconfigured',revision:0,ruleVersion:null,asOf,settledAt:null,balance:null,issued:null,spent:null,energyStored:null,energyConverted:null,energyIssued:null,projectedIncome:null,core:null,historicalStage:null,weeklyLdp:{numerator:0,denominator:1},initialLdp:null,historicalStatus:'unconfigured',historicalRuleVersion:null,historicalIssued:null,lots:[],galaxyContributions:[],catalog:[],assets:[],placements:[],pendingSourcesCount:0,unconfiguredSourceCount:0,pendingCorrections:[]})
    if(url.pathname==='/api/v2/civilization/reports')return Response.json({...identity,status:'pending',period:'week',scopeId,start:null,endExclusive:null,timezone:null,settledDp:null,estimatedCurrentWeekDp:null,settledWeeks:[],sourceSummary:null,events:[],definition:'时区待确认'})
    if(url.pathname==='/api/v2/surface/navigation')return Response.json({workspaceId:'private-test',revision:1,planets:[p,p2],plots,references:[],links:[],routes:[]})
    if(url.pathname==='/api/v1/planner')return Response.json({tasks:[{title:'温习缓存',day:localDay(),goal:'goal',minutes:20,done:false},{title:'已完成安排',day:localDay(),goal:'goal',minutes:5,done:true},{title:'未来任务',day:'9999-01-01',goal:'goal',minutes:15,done:false}]})
    if(url.pathname==='/api/v1/echoes')return Response.json({due:[{id:'r1'}],upcoming:null})
    return base(input,init)
  })
  vi.stubGlobal('fetch',api)
  const openSuggestions=vi.fn(),setup=props({bodies:[g,p,g2,p2],workspaceId:'private-test',onOpenSuggestions:openSuggestions})
  const {container}=render(<V2RWorkbench {...setup}/>)
  await waitFor(()=>expect(container.querySelector('[data-v2r-growth]')?.getAttribute('data-status')).toBe('ready'))
  expect(container.querySelector('[data-g3-recent-learning]')).toBeTruthy()
  expect(screen.queryByText('未来任务')).toBeNull()
  expect(container.querySelector('[data-g3-review-board]')).toBeTruthy()
  expect(container.querySelector('[data-growth-stage=pending] strong')?.textContent).toBe('1')
  expect(container.querySelector('[data-growth-stage=construction] strong')?.textContent).toBe('2')
  expect(container.querySelector('[data-growth-stage=uncertain] strong')?.textContent).toBe('1')
  expect(container.querySelector('[data-growth-stage=complete] strong')?.textContent).toBe('尚未记录')
  const galaxy=container.querySelector('[data-macro-body-id=g]')!
  fireEvent.keyDown(galaxy,{key:'Enter'})
  expect(container.querySelector('[data-v2r-workbench]')?.getAttribute('data-scope-id')).toBe('g')
  expect(container.querySelector('[data-growth-stage=construction] strong')?.textContent).toBe('1')
  expect(container.querySelector('[data-growth-stage=uncertain]')).toBeNull()
  expect(container.querySelectorAll('canvas')).toHaveLength(0)
  expect(setup.onOpenUniverse).not.toHaveBeenCalled()
  const tabs=screen.getByRole('tablist')
  expect(within(tabs).getAllByRole('tab')).toHaveLength(4)
  fireEvent.click(within(tabs).getByRole('tab',{name:'认知核心'}))
  fireEvent.click(screen.getByText('核心管理')); click('查看建议');expect(openSuggestions).toHaveBeenCalledTimes(1)
  expect((await screen.findByTestId('e7-resource-balance')).textContent).toBe('规则待确认')
  // Explicit full-width row: the heavy E7 content is not a sibling column of the construction card.
  const core=container.querySelector('.v2rw-core-view')!,hero=core.querySelector('[data-core-hero]')!,growthRow=core.querySelector('[data-core-growth-row]')!
  expect(hero.parentElement).toBe(core)
  expect(growthRow.parentElement).toBe(core)
  expect(hero.querySelector('[data-v2r-macro-map]')).toBeTruthy()
  expect(hero.querySelector('[data-v2r-growth]')).toBeTruthy()
  expect(hero.querySelector('[data-testid=e7-growth-overview]')).toBeNull()
  expect(growthRow.querySelectorAll('[data-testid=e7-growth-overview]')).toHaveLength(1)
  expect(hero.nextElementSibling).toBe(growthRow)
  expect(growthRow.nextElementSibling?.querySelector('[data-g3-review-board]')).toBeTruthy()
  expect(core.firstElementChild?.hasAttribute('data-g3-recent-learning')).toBe(true)
  expect(growthRow.querySelector('[data-e7-building-detail] details')?.hasAttribute('open')).toBe(false)
  expect(api.mock.calls.every(([,init])=>(init?.method??'GET')==='GET')).toBe(true)
  expect(api.mock.calls.some(([url])=>new URL(url,'http://localhost').pathname.endsWith('/economy/settle'))).toBe(false)
})

test('duplicate knowledge references do not count twice; inconsistent state is not silently upgraded',()=>{
  const plots=[plot('a','k','p','pending'),plot('duplicate','k','p','pending'),plot('b','bad','p','unlocked',{stage:0}),plot('c','other','p2','unlocked')]
  expect(summarizeGrowth(plots,new Set(['p']))).toEqual({knowledge:2,plots:3,districts:1,pending:1,construction:0,uncertain:1})
  expect(summarizeToday([{title:'overdue',day:'2026-01-01',goal:'g',minutes:10,done:false},{title:'finished',day:'2026-01-02',goal:'g',minutes:20,done:true}], '2026-01-02')).toMatchObject({today:1,done:1,minutes:10})
})


test('structured AI notes stay separate and retain provenance through an actual owner snapshot; source alone never classifies a personal note',async()=>{
  const meta={kind:'ai',origin:'guide-reply',replyId:'r-stable',replyDigest:'reply-digest',promptDigest:'prompt-digest',model:'actual-local',mode:'local',createdAt:'2026-12-25T08:00:00Z',candidateTopic:'Cache Lab'}
  const records=[{id:'personal',body:'# My note',source:'AI 笔记（用户原文）'}, {id:'ai-id',body:'# Explanation',source:'AI 向导',metadata:meta}]
  let owned=false
  const base=workspaceApi()
  vi.stubGlobal('fetch',vi.fn(async(input:string|URL,init?:RequestInit)=>{
    const url=new URL(input,'http://localhost')
    expect(url.searchParams.get('path')).toBe(workspace.path)
    if(url.pathname==='/api/v1/notes')return Response.json(records)
    if(url.pathname.startsWith('/api/v2/library/note/')){const id=decodeURIComponent(url.pathname.split('/').at(-1)??'');const found=records.find(note=>note.id===id);return found?Response.json({note:{...found,expected_version:'v1'},resolvedId:id,references:[],attachments:[],versions:[],strict:true,agentReadable:false,shareEligible:false,galaxyIds:[],planetIds:[]}):new Response(null,{status:404})}
    if(url.pathname==='/api/v2/surface/navigation')return Response.json({workspaceId:'private-test',revision:owned?2:1,planets:[],plots:owned?[plot('owned-plot','knowledge','p','pending',{noteId:'ai-id',sourceNoteId:'ai-id',noteIds:['ai-id'],name:'Cache Lab'})]:[],references:[],links:[],routes:[]})
    return base(input,init)
  }))
  const p=props({workspaceId:'private-test'})
  const {container,rerender}=render(<V2RWorkbench {...p}/>)
  openKnowledge()
  await screen.findByRole('button',{name:'Explanation'})
  await waitFor(()=>expect(container.querySelector('[data-note-id="ai-id"]')?.getAttribute('data-note-mount')).toBe('unmounted'))
  expect(container.querySelector('[data-note-group=personal] [data-note-id="personal"]')?.getAttribute('data-note-kind')).toBe('personal')
  expect(container.querySelector('[data-note-group=ai] [data-note-id="ai-id"]')).toBeTruthy()
  expect(container.querySelector('[data-note-group=personal] [data-note-id="ai-id"]')).toBeNull()
  click('Explanation')
  const reader=container.querySelector('[data-v2r-reader]')!
  await waitFor(()=>expect(reader.getAttribute('data-note-kind')).toBe('ai'))
  expect(reader.querySelector('[data-ai-note-provenance]')?.getAttribute('data-ai-reply-id')).toBe('r-stable')
  expect(reader.querySelector('[data-ai-note-provenance]')?.textContent).toContain('Cache Lab')
  fireEvent.click(within(reader as HTMLElement).getByRole('button',{name:'查看原文'}))
  expect(reader.querySelector('[data-note-markdown-original]')?.textContent).toBe('# Explanation')
  owned=true
  rerender(<V2RWorkbench {...p} notesRevision={1}/> )
  await waitFor(()=>expect(reader.getAttribute('data-note-mount')).toBe('owned'))
  expect(reader.getAttribute('data-entity-id')).toBe('ai-id')
  expect(reader.querySelector('[data-ai-owner-plot-id="owned-plot"]')?.textContent).toBe('Cache Lab')
  expect(reader.querySelector('[data-ai-note-provenance]')?.getAttribute('data-ai-reply-id')).toBe('r-stable')
  click('返回笔记列表')
  fireEvent.click(screen.getByRole('tab',{name:'认知核心'}))
  expect(container.querySelector('[data-note-group=ai] [data-note-id="ai-id"]')).toBeNull()
  fireEvent.click(screen.getByText('待整理 AI 笔记'))
  expect(await screen.findByText('暂无未挂载 AI 笔记')).toBeTruthy()
})


test('C2 exact deep Unicode body hit opens the same versioned original at the authoritative offset',async()=>{
 const needle='DEEP_MARK_实际命中',prefix='# 深层笔记\n'+('😀前置内容'.repeat(2500))+'\n',body=prefix+needle+'\n后续原文',offset=Array.from(prefix).length,length=Array.from(needle).length,start=offset-80
 const record={id:'deep-note',body,source:'真实来源',expected_version:'deep-v1'}
 const hit={noteId:record.id,title:'深层笔记',source:record.source,kind:'personal',version:record.expected_version,excerpt:Array.from(body).slice(start,start+400).join(''),matchOffset:offset,excerptOffset:start,matchLength:length,matchField:'body',strict:true,agentReadable:false,shareEligible:false,galaxyIds:[],planetIds:[],plotIds:[]}
 const base=workspaceApi([record])
 vi.stubGlobal('fetch',vi.fn(async(input:string|URL,init?:RequestInit)=>{
  const url=new URL(input,'http://localhost')
  if(url.pathname==='/api/v2/library/search'){expect(JSON.parse(String(init?.body))).toMatchObject({path:workspace.path,query:needle});return Response.json({results:[hit],omitted:0})}
  if(url.pathname==='/api/v2/library/note/'+record.id)return Response.json({note:record,resolvedId:record.id,references:[],attachments:[],versions:[],strict:true,agentReadable:false,shareEligible:false,galaxyIds:[],planetIds:[]})
  return base(input,init)
 }))
 const {container}=render(<V2RWorkbench {...props()}/>)
 openKnowledge()
 await screen.findByRole('button',{name:'深层笔记'})
 fireEvent.change(screen.getByRole('searchbox'),{target:{value:needle}})
 await waitFor(()=>expect(container.querySelector('[data-library-match-offset]')?.getAttribute('data-library-match-offset')).toBe(String(offset)))
 expect(offset).toBeGreaterThan(10000)
 expect(container.querySelector('[data-library-match-fragment]')?.textContent).toBe(needle)
 click('深层笔记')
 const reader=await screen.findByRole('article',{name:'深层笔记'})
 await waitFor(()=>expect(reader.querySelector('[data-note-match-offset]')?.textContent).toBe(needle))
 expect(reader.getAttribute('data-entity-id')).toBe(record.id)
 expect(reader.querySelector('[data-note-match-offset]')?.getAttribute('data-note-match-offset')).toBe(String(offset))
 expect(reader.querySelector('[data-note-markdown-original]')?.textContent).toBe(body)
})

test('growth guidance uses scoped plot identity and separates evidence, resources and inspection',async()=>{
  const planet=body('p','微积分','g')
  const plots=[
    plot('a','limits','p','pending'), plot('duplicate','limits','p','pending'),
    plot('b','derivative','p','pending'), plot('problem','bad','p','pending',{sourceMissing:true}),
    plot('c','series','p','unlocked',{evidenceTaskIds:['task1','task1']}),
    plot('d','proof','p','unlocked',{evidenceTaskIds:['task1','task2']}),
  ]
  let unlocked=false
  const base=workspaceApi([{id:'note:derivative',body:'# 导数的定义',source:'教材'}])
  vi.stubGlobal('fetch',async(input:string|URL,init?:RequestInit)=>{
    if(new URL(input,'http://localhost').pathname==='/api/v2/surface/navigation')
      return Response.json({workspaceId:'private-test',revision:1,planets:[planet],plots:unlocked?plots.map(p=>p.id==='b'?{...p,status:'unlocked',stage:1,evidenceTaskIds:['task3']}:p):plots,references:[],links:[],routes:[]})
    return base(input,init)
  })
  const setup=props({bodies:[body('g','数学','','星系'),planet],onOpenPlot:vi.fn(),onOpenSuggestions:vi.fn()})
  const {container,rerender}=render(<V2RWorkbench {...setup}/>)
  fireEvent.click(screen.getByRole('button',{name:'数学 · 星系'}))
  const picker=await screen.findByRole('combobox',{name:'选择目标地块'})
  expect(within(picker).getAllByRole('option')).toHaveLength(2)
  expect(screen.getByText(/需通过本知识核验任务的全部标准/)).toBeTruthy()
  fireEvent.change(picker,{target:{value:'b'}})
  expect(container.querySelector('[data-growth-target]')?.getAttribute('data-growth-target')).toBe('b')
  click('阅读源笔记')
  const reader=await screen.findByRole('article',{name:'导数的定义'})
  expect(reader.getAttribute('data-entity-id')).toBe('note:derivative')
  expect(reader.getAttribute('data-knowledge-plot-context')).toBe('b')
  expect(setup.onOpenPlot).not.toHaveBeenCalled()
  click('返回笔记列表')
  click('在三维中定位')
  expect(setup.onOpenPlot).toHaveBeenCalledWith('p','b')
  click('核心与资源')
  expect(document.activeElement).toBe(screen.getByRole('heading',{name:'认知核心'}))
  expect(container.querySelector('[data-core-ledger] strong')?.textContent).toBe('2')
  expect(container.querySelector('[data-core-ledger]')?.textContent).toContain('能量转化尚未记录')
  expect(container.querySelector('[data-core-inspection]')?.textContent).toContain('巡检建议')
  click('返回上一级')
  expect(container.querySelector('[data-v2r-workbench]')?.getAttribute('data-scope-id')).toBe('g')
  expect(container.querySelector('[data-growth-target]')?.getAttribute('data-growth-target')).toBe('b')
  expect(screen.getByText(/无已批准的量化条件/)).toBeTruthy()
  unlocked=true
  rerender(<V2RWorkbench {...setup} dashboardRevision={1}/>)
  await screen.findByRole('heading',{name:'下一步 · 跟进在建地块'})
  expect(container.querySelector('[data-growth-target]')?.getAttribute('data-growth-target')).toBe('b')
  expect(container.querySelector('[data-growth-stage=construction] strong')?.textContent).toBe('3')
  expect(container.querySelector('[data-growth-stage=complete] strong')?.textContent).toBe('尚未记录')
  expect(container.querySelector('canvas')).toBeNull()
})

test('core tab restores the knowledge search and page without losing its scope',async()=>{
  vi.stubGlobal('fetch',workspaceApi(Array.from({length:30},(_,i)=>({id:'n'+i,body:'课程 '+i,source:''}))))
  const {container}=render(<V2RWorkbench {...props({bodies:[body('g','数学','','星系')]})}/>)
  fireEvent.click(screen.getByRole('button',{name:'数学 · 星系'}))
  fireEvent.change(screen.getByRole('searchbox'),{target:{value:'课程'}})
  const paging=await screen.findByRole('navigation',{name:'笔记分页'})
  fireEvent.click(within(paging).getByRole('button',{name:'下一页'}))
  fireEvent.click(screen.getByRole('tab',{name:'认知核心'}))
  fireEvent.click(screen.getByRole('tab',{name:'知识库'}))
  expect((screen.getByRole('searchbox') as HTMLInputElement).value).toBe('课程')
  expect(container.querySelector('[data-v2r-workbench]')?.getAttribute('data-scope-id')).toBe('g')
  expect(await screen.findByRole('button',{name:'课程 24'})).toBeTruthy()
})

test('empty plots lead to the workbench reader and historical contributions load only on demand',async()=>{
  const api=workspaceApi([{id:'n',body:'# 极限',source:'教材'}])
  vi.stubGlobal('fetch',api)
  const setup=props({onOpenPlot:vi.fn()})
  const {container}=render(<V2RWorkbench {...setup}/>)
  fireEvent.click(await screen.findByRole('button',{name:'选择笔记'}))
  expect(document.activeElement?.id).toBe('v2rw-notes-title')
  fireEvent.click(await screen.findByRole('button',{name:'极限'}))
  expect(await screen.findByText('知识地块操作')).toBeTruthy()
  expect(setup.onOpenNotes).not.toHaveBeenCalled()
  click('返回笔记列表')
  click('核心与资源')
  const calls=()=>api.mock.calls.map(([url])=>new URL(url,'http://localhost')).filter(url=>url.pathname==='/api/v1/contributions')
  expect(calls()).toHaveLength(0)
  const offset=api.mock.calls.length
  const row={id:'event-1',name:'极限核验',kind:'M',raw:2,at:'2026-01-01T00:00:00Z'}
  api.mockResolvedValueOnce(Response.json([row,row]))
  click('查看历史贡献')
  expect(await screen.findAllByText('极限核验')).toHaveLength(1)
  expect(api.mock.calls.slice(offset).map(([url,init])=>[new URL(url,'http://localhost').pathname,init?.method??'GET'])).toEqual([['/api/v1/contributions','GET']])
  expect(container.querySelector('[data-contribution-history] form')).toBeNull()
  await waitFor(()=>expect(calls()[0]?.searchParams.get('path')).toBe(workspace.path))
  click('返回认知核心')
  expect(container.querySelector('[data-core-ledger]')).toBeTruthy()
})



test('archived planets and satellites leave the ordinary desk, but raw recovery choices and shared notes stay available',async()=>{
  const galaxy=body('g','计算机系统','','星系')
  const source={...body('archived','历史计算','g'),celestial:'行星'} as const
  const active={...body('active','现行计算','g'),celestial:'行星'} as const
  const archived={...source,archived:true} as const
  const satellite={...body('past-moon','历史卫星',source.id),celestial:'卫星'} as const
  const all=[galaxy,archived,active,satellite]
  const sourceOnly={id:'history-note',body:'# 已归档私人原文',source:''}
  const shared={id:'shared-note',body:'# 活跃共享原文',source:''}
  const links=[{node:sourceOnly.id,target:archived.id,kind:'投影'},
    {node:shared.id,target:archived.id,kind:'投影'},{node:shared.id,target:active.id,kind:'投影'}]
  const base=workspaceApi([sourceOnly,shared],{aliases:{},links})
  const api=vi.fn(async(input:string|URL,init?:RequestInit)=>{
    if(new URL(input,'http://127.0.0.1').pathname==='/api/v2/surface/navigation')return Response.json({
      workspaceId:'private-test',revision:1,planets:[archived,active,satellite],
      plots:[plot('history-only','past','archived','pending'),plot('shared-plot','present','active','pending')],
      references:[],links:[],routes:[],
    })
    return base(input,init)
  })
  vi.stubGlobal('fetch',api)
  const applied=vi.fn(),setup=props({bodies:all,onPlanetLifecycleApplied:applied})
  const {container,rerender}=render(<V2RWorkbench {...setup}/>)
  openKnowledge()
  await screen.findByRole('button',{name:'活跃共享原文'})
  expect(screen.queryByRole('button',{name:'已归档私人原文'})).toBeNull()
  click('计算机系统')
  expect(screen.getByRole('button',{name:'现行计算'})).toBeTruthy()
  expect(screen.queryByRole('button',{name:'历史计算'})).toBeNull()
  expect(container.querySelector('[data-macro-body-id="archived"],[data-macro-body-id="past-moon"]')).toBeNull()
  expect(container.querySelector('[data-growth-stage=pending] strong')?.textContent).toBe('1')
  fireEvent.click(screen.getByRole('tab',{name:'认知核心'}))
  fireEvent.click(screen.getByText('核心管理'))
  fireEvent.click(await screen.findByText('行星归档与恢复'))
  const picker=screen.getByRole('combobox',{name:'行星'})
  const historical=within(picker).getByRole('option',{name:'历史计算（已归档）'})
  expect((historical as HTMLOptionElement).value).toBe('archived')
  fireEvent.change(picker,{target:{value:'archived'}})
  expect(screen.getByRole('button',{name:'预览恢复'})).toBeTruthy()
  expect(applied).not.toHaveBeenCalled()
  expect(api.mock.calls.every(([,init])=>!init?.method)).toBe(true)
  const noteReadsBeforeReturn=api.mock.calls.filter(([url])=>new URL(url,'http://localhost').pathname==='/api/v1/notes').length
  click('返回上一级')
  rerender(<V2RWorkbench {...setup} bodies={[galaxy,source,active,satellite]}/>)
  expect(screen.getByRole('button',{name:'历史计算'})).toBeTruthy()
  expect(await screen.findByRole('button',{name:'已归档私人原文'})).toBeTruthy()
  expect(api.mock.calls.filter(([url])=>new URL(url,'http://localhost').pathname==='/api/v1/notes').length).toBeGreaterThan(noteReadsBeforeReturn)
})
test('approved persisted stage 2–4 is displayed distinctly from first independent unlock',()=>{
 const plots=[plot('a','ka','p','unlocked',{stage:1,stageRuleVersion:'stages:1',evidenceTaskIds:['t1']}),
  plot('b','kb','p','unlocked',{stage:3,stageRuleVersion:'stages:1',evidenceTaskIds:['t2']}),
  plot('c','kc','p','unlocked',{stage:4,stageRuleVersion:'stages:1',evidenceTaskIds:['t3']}),
  plot('d','kd','p','pending',{stage:0,stageRuleVersion:'stages:1',evidenceTaskIds:[]})]
 const navigation={workspaceId:'one',revision:'actual',planets:[],plots,links:[],references:[],routes:[]}
 const {container}=render(<GrowthSummary navigation={{state:'ready',data:navigation}} t={s=>s} select={vi.fn()} onRead={vi.fn()} hasNotes/>)
 expect(container.querySelector('[data-growth-stage=pending] strong')?.textContent).toBe('1')
 expect(container.querySelector('[data-growth-stage=construction] strong')?.textContent).toBe('1')
 expect(container.querySelector('[data-growth-stage=complete] strong')?.textContent).toBe('2')
 expect(container.querySelector('[data-growth-stage-breakdown]')?.textContent).toContain('阶段 2：0 · 3：1 · 4：1')
 expect(container.querySelector('[data-growth-stage=uncertain]')).toBeNull()
})

test('folded R08 workbench defers full E5 and E7 until explicitly opened; closing cancels, scope changes reject prior detail',async()=>{
  const regular=workspaceApi()
  const expensive:{path:string;scope:string|null;signal?:AbortSignal|null}[]=[]
  vi.stubGlobal('fetch',vi.fn((input:string|URL,init?:RequestInit)=>{
    const u=new URL(input,'http://localhost')
    if(u.pathname==='/api/v2/learning/mastery'||u.pathname.startsWith('/api/v2/civilization/')){
      expensive.push({path:u.pathname,scope:u.searchParams.get('scopeId'),signal:init?.signal})
      return new Promise<Response>((_resolve,reject)=>init?.signal?.addEventListener('abort',()=>reject(new DOMException('aborted','AbortError')),{once:true}))
    }
    return regular(input,init)
  }))
  const {container,rerender}=render(<V2RWorkbench {...props({workspaceId:'private-test',profileInstanceId:'p1'})}/>)
  await screen.findByText('本区间没有核验与复习事件。可从今天的任务或复习开始。')
  expect(expensive).toHaveLength(0)
  const details=screen.getByText('近期学习成果、复习明细与资源',{exact:true}).closest('details')!
  expect(details.open).toBe(false)
  fireEvent.click(details.querySelector('summary')!)
  await waitFor(()=>expect(expensive).toHaveLength(4))
  expect(expensive.every(r=>r.signal&&!r.signal.aborted)).toBe(true)
  fireEvent.click(details.querySelector('summary')!)
  await waitFor(()=>expect(expensive.every(r=>r.signal?.aborted)).toBe(true))
  expect(container.querySelector('[data-testid="e7-growth-overview"]')).toBeNull()
  fireEvent.click(details.querySelector('summary')!)
  await waitFor(()=>expect(expensive).toHaveLength(8))
  rerender(<V2RWorkbench {...props({workspaceId:'private-test',profileInstanceId:'p2'})}/>)
  await waitFor(()=>expect(expensive.every(r=>r.signal?.aborted)).toBe(true))
  expect(screen.getByText('近期学习成果、复习明细与资源',{exact:true}).closest('details')?.open).toBe(false)
  expect(expensive).toHaveLength(8)
})

test('A0 English today card, review heading and domain entry retain their actions',async()=>{
 const p=props({language:'en',onOpenDomain:vi.fn(),onOpenPlot:vi.fn()})
 vi.stubGlobal('fetch',workspaceApi())
 const {container}=render(<DisplayContext.Provider value={s=>translateInterfaceText('en',s)}><V2RWorkbench {...p}/></DisplayContext.Provider>)
 const today=await screen.findByRole('region',{name:"Today's actions"})
 expect(within(today).getByRole('button',{name:'Plan and recall'})).toBeTruthy()
 expect(within(today).getByRole('button',{name:/Learning route/})).toBeTruthy()
 fireEvent.click(within(today).getByRole('button',{name:/Review today/}))
 expect(await screen.findByRole('heading',{name:'Review assessment'})).toBeTruthy()
 expect(await screen.findByRole('button',{name:'Start review within budget'})).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'Back to knowledge workbench'}))
 const domain=container.querySelector<HTMLElement>('[data-testid="v2r-open-domain"]')!
 expect(domain.textContent).toBe('Planet and domain approval');fireEvent.click(domain)
 expect(p.onOpenDomain).toHaveBeenCalledTimes(1)
})


test.each([false,true])('direct Home due-unit opening focuses only until return unless interrupted (%s)',async(interrupted)=>{
 const previous=Object.getOwnPropertyDescriptor(HTMLElement.prototype,'scrollIntoView'),scroll=vi.fn()
 Object.defineProperty(HTMLElement.prototype,'scrollIntoView',{configurable:true,writable:true,value:scroll})
 try{
  const unit={id:'focus-unit',unitId:'focus-unit',cycle:'focus-cycle',revision:1,knowledgeId:'k-focus',taskId:'t-focus',criterionIndex:0,scopeBodyIds:[],scope:'目标复习',question:'真实合成指定问题',standard:'实际冻结标准',dimension:'理解',due:'2026-12-26T09:00:00+00:00',stage:1,minutes:2,risk:2,actualState:'due',prediction:null,scopeTarget:{eligible:true,galaxyIds:['g1'],noteIds:[]},history:[],isDue:true,reviewPaused:false}
  const identity={workspaceId:'private-test',profileInstanceId:null},provider={mode:'skip',model:'',nativeTools:'untested'}
  const q={...identity,units:[unit],due:[unit],future:[],goals:[],regions:[],trust:[],scopeId:'universe',goalId:null,policy:{revision:1,budgetMinutes:12,scopes:{}},provider,cliProviders:[]}
  const overview={...learningSummary,learning:{...learningSummary.learning,reviewDueCount:1,dueReviews:[{id:unit.unitId,knowledgeId:unit.knowledgeId,plotId:null,scope:unit.scope,dimension:unit.dimension,standard:unit.standard,due:unit.due,overdue:false,action:'open-review'}]}}
  const fallback=workspaceApi();let settle:((r:Response)=>void)|undefined
  vi.stubGlobal('fetch',vi.fn(async(input:string|URL,init?:RequestInit)=>{
   const path=new URL(input,'http://localhost').pathname
   if(path==='/api/v2/learning-overview')return Response.json(overview)
   if(path==='/api/v2/learning/reviews')return Response.json(q)
   if(path.endsWith('/reviews/units/focus-unit'))return new Promise<Response>(resolve=>{settle=resolve})
   return fallback(input,init)
  }))
  render(<V2RWorkbench {...props({workspaceId:'private-test',profileInstanceId:undefined})}/>)
  const opener=await screen.findByRole('button',{name:'进入复习'})
  opener.focus();fireEvent.click(opener)
  await waitFor(()=>expect(settle).toBeDefined())
  expect(scroll).not.toHaveBeenCalled()
  if(interrupted)fireEvent.wheel(document.body,{deltaY:100})
  settle!(Response.json({...identity,unitId:unit.unitId,unit,provider,cliProviders:[]}))
  await screen.findByText(unit.question)
  const heading=screen.getByTestId('e6-review-unit').querySelector<HTMLElement>('[data-e6-question-focus]')!
  if(interrupted){expect(scroll).not.toHaveBeenCalled();expect(document.activeElement).not.toBe(heading)}
  else{expect(scroll).toHaveBeenCalledTimes(1);expect(document.activeElement).toBe(heading)}
  fireEvent.click(screen.getByRole('button',{name:'返回知识工作台'}))
  expect(document.activeElement).toBe(opener)
  expect(scroll).toHaveBeenCalledTimes(interrupted?0:1)
 }finally{if(previous)Object.defineProperty(HTMLElement.prototype,'scrollIntoView',previous);else Reflect.deleteProperty(HTMLElement.prototype,'scrollIntoView')}
})
