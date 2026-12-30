import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {Backup} from './Backup'
import {C6Tasks} from './C6Tasks'
import {F1LifecycleImpact,type F1LearningImpact} from './F1LifecycleImpact'
import {confirmD4Classification,type D4ClassificationRequest} from './D4ReclassificationClient'
vi.mock('./Display',()=>({useText:()=> (s:string)=>s}))
vi.mock('./WorkspacePicker',()=>({useLocation:()=>({path:'',managed:false})}))
const sha='a'.repeat(64)
const preview={format:'cognisphere.backup.v2',packageSha256:sha,workspaceId:'w',counts:{notes:2,historicalTaskRecords:1},restores:['知识和历史任务'],notRestored:['AI密钥与旧授权'],destination:'/safe/copy',previewToken:'actual-preview-token'}
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
test('private restore uses parent/name and exact preview then cancel or confirm; no legacy direct restore',async()=>{
 const calls:{path:string;params:URLSearchParams;body?:BodyInit|null}[]=[]
 vi.stubGlobal('fetch',vi.fn(async (input:string,init?:RequestInit)=>{
  const url=new URL(input,'http://local');calls.push({path:url.pathname,params:url.searchParams,body:init?.body})
  if(url.pathname.endsWith('/preview'))return Response.json({...preview,destination:url.searchParams.get('destination')})
  if(url.pathname.endsWith('/confirm'))return Response.json({detail:{code:'restored_not_activated',restored_path:'/safe/copy2'}},{status:409})
  throw Error('unexpected route '+url.pathname)
 }))
 render(<Backup token="fixture" active={false}/>);fireEvent.click(screen.getByText('备份与迁移'))
 const file=new File(['synth'],'backup.zip',{type:'application/zip'})
 fireEvent.change(screen.getByLabelText('备份文件'),{target:{files:[file]}})
 fireEvent.change(screen.getByLabelText('新工作区名称'),{target:{value:'copy'}})
 fireEvent.change(screen.getByLabelText('或手动填写现有父目录'),{target:{value:'/safe'}})
 fireEvent.click(screen.getByRole('button',{name:'查看恢复预览'}));const first=await screen.findByTestId('f1-restore-preview')
 expect(first.textContent).toContain('AI密钥与旧授权');expect(calls).toHaveLength(1);expect(calls[0].body).toBe(file)
 fireEvent.click(within(first).getByRole('button',{name:'取消预览'}));expect(screen.queryByTestId('f1-restore-preview')).toBeNull();expect(calls).toHaveLength(1)
 fireEvent.change(screen.getByLabelText('新工作区名称'),{target:{value:'copy2'}})
 fireEvent.click(screen.getByRole('button',{name:'查看恢复预览'}));const next=await screen.findByTestId('f1-restore-preview')
 fireEvent.click(within(next).getByRole('button',{name:'确认恢复并打开新工作区'}))
 await waitFor(()=>expect(screen.getByRole('status').textContent).toContain('未切换工作区'))
 expect(calls.map(x=>x.path)).toEqual(['/api/v2/portable/restore/preview','/api/v2/portable/restore/preview','/api/v2/portable/restore/confirm'])
 expect(calls[2].params.get('previewToken')).toBe(preview.previewToken);expect(calls[2].params.get('destination')).toBe('/safe/copy2');expect(calls[2].body).toBe(file)
})
test('restored C6 maintenance record is read-only, retains prior status and cannot reopen',async()=>{
 const row={id:'history-inspection',kind:'maintenance',status:'invalidated',priorStatus:'paused',historical:true,version:4,label:'历史巡检',requiresReapproval:true,receiptIds:['actual-r1'],scopeId:null,checkpoint:null,sourceRefs:[]}
 const requests:string[]=[];const reopen=vi.fn()
 vi.stubGlobal('fetch',vi.fn(async (url:string,init?:RequestInit)=>{requests.push(url);expect(init?.method).toBe('GET');return Response.json(url.includes('/maintenance/')?row:[row])}))
 render(<C6Tasks path="/synthetic/new" token="t" onOpenTask={reopen}/>);fireEvent.click(await screen.findByRole('button',{name:/历史巡检/}))
 const details=await screen.findByTestId('f1-transferred-task-history');expect(details.textContent).toContain('已暂停')
 expect(screen.queryByRole('button',{name:'打开同一任务与审阅'})).toBeNull();expect(screen.queryByRole('button',{name:'恢复前重新校验'})).toBeNull();expect(screen.queryByRole('button',{name:'取消任务'})).toBeNull()
 expect(reopen).not.toHaveBeenCalled();expect(requests.some(x=>x.includes('/maintenance/history-inspection'))).toBe(true)
})
test('F1 impact only shows actual safe rows and restricted counts, including archived seed proof',()=>{
 const impact:F1LearningImpact={outcomeProjects:[{projectId:'project1',items:[{itemId:'item1',receiptId:'actual-r1',status:'accepted',privateBody:'DO-NOT-RENDER'}]}],assessmentReceipts:[],examinationReceipts:[],buildings:[{plotId:'plot1',stage:0,historicalStage:4}],reviews:[{unitId:null,seedId:'seed1',state:'archived-seed-proof',historyCount:0}],growthAssets:[{assetId:'asset1',action:'follows-stable-plot'}],growthAwards:[],publicTemplateReferences:{public_refs:1},restrictedCounts:{projectItems:2},unknown:[{category:'projectEvidence',count:1}],preservesHistory:true,noDuplicateRewards:true}
 render(<F1LifecycleImpact impact={impact}/>);const region=screen.getByRole('region',{name:'学习成果、复习与成长实际影响'});expect(region.textContent).toContain('seed1');expect(region.textContent).toContain('因资料权限未展开（仅计数）');expect(region.textContent).not.toContain('DO-NOT-RENDER');expect(region.textContent).toContain('尚未核明的实际依赖')
})
test('migration confirmation rejects a receipt not bound to the exact preview impact revision',async()=>{
 const request:D4ClassificationRequest={mode:'move',reason:'fixture',requestKey:'request',moves:[{plotId:'p',targetPlanetId:'g'}]}
 vi.stubGlobal('fetch',vi.fn(async()=>Response.json({changeId:'actual1',bodies:[],mode:'move',migrations:[],impactRevision:'different'})))
 await expect(confirmD4Classification({path:'/safe',token:'t'},request,'actual-token','expected')).rejects.toThrow('影响版本')
})
