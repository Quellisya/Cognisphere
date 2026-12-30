import {afterEach,expect,test,vi} from 'vitest'
import {act,cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {Backup} from './Backup'
vi.mock('./Display',()=>({useText:()=> (s:string)=>s}))
vi.mock('./WorkspacePicker',()=>({useLocation:()=>({path:'',managed:false})}))
vi.mock('./saveFile',()=>({saveError:'保存失败',saveFile:async(_name:string,make:()=>Promise<Blob>)=>{await make();return true}}))
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
const props={token:'fixture',active:true,workspacePath:'E:/synthetic',workspaceId:'workspace',profileInstanceId:'profile-1',activationEpoch:1}
const response=(excluded?:boolean)=>Response.json({format:'cognisphere.backup.v2',packageSha256:'a'.repeat(64),counts:{},restores:['原始资料'],notRestored:['受管快照'],data:'QQ==',...(excluded?{managedSnapshotsExcluded:true}:{})})
const receipt='synthetic-opaque-receipt'
const blocked=(token=receipt)=>Response.json({detail:{code:'managed-snapshots-excluded',message:'explicit approval',exclusionReceipt:token,expiresInSeconds:300}},{status:409})
const open=()=>{render(<Backup {...props}/>);fireEvent.click(screen.getByText('备份与迁移'));fireEvent.click(screen.getByText('导出工作区备份'))}
const explicit='确认排除受管快照，仅导出原始资料'
test('exact 409 requests explicit source-only backup, no automatic retry or silent omission',async()=>{
 const mock=vi.fn().mockResolvedValueOnce(blocked()).mockResolvedValueOnce(response(true));vi.stubGlobal('fetch',mock)
 open();await screen.findByRole('button',{name:explicit})
 expect(mock).toHaveBeenCalledTimes(1);expect(String(mock.mock.calls[0][0])).not.toContain('excludeManagedSnapshots')
 fireEvent.click(screen.getByRole('button',{name:explicit}))
 await waitFor(()=>expect(screen.getByRole('status').textContent).toBe('备份已生成'))
 expect(new URL(mock.mock.calls[1][0],'http://localhost').searchParams.get('excludeManagedSnapshots')).toBe('true')
 expect(String(mock.mock.calls[1][0])).not.toContain(receipt)
 expect(mock.mock.calls[0][1].headers['X-Managed-Exclusion-Receipt']).toBeUndefined()
 expect(mock.mock.calls[1][1].headers['X-Managed-Exclusion-Receipt']).toBe(receipt)
 expect(document.body.innerHTML).not.toContain(receipt)
 expect(screen.getByText(/此包明确排除受管快照/)).toBeTruthy()
})
test('generic 409 cannot enable exclusion; unexpected omission marker on ordinary export refuses save',async()=>{
 const mock=vi.fn().mockResolvedValueOnce(Response.json({detail:{code:'different'}},{status:409})).mockResolvedValueOnce(response(true));vi.stubGlobal('fetch',mock)
 open();await waitFor(()=>expect(screen.getByRole('status').textContent).toBe('保存失败'))
 expect(screen.queryByRole('button',{name:explicit})).toBeNull()
 fireEvent.click(screen.getByText('导出工作区备份'));await waitFor(()=>expect(mock).toHaveBeenCalledTimes(2))
 await waitFor(()=>expect(screen.getByRole('status').textContent).toBe('保存失败'))
 expect(screen.queryByText(/此包明确排除受管快照/)).toBeNull()
})
test('explicit source-only response without exact backup marker fails closed; cancel sends nothing',async()=>{
 const mock=vi.fn().mockResolvedValueOnce(blocked()).mockResolvedValueOnce(blocked()).mockResolvedValueOnce(response(false));vi.stubGlobal('fetch',mock)
 open();await screen.findByRole('button',{name:explicit})
 fireEvent.click(screen.getByText('取消本次导出'));expect(mock).toHaveBeenCalledTimes(1)
 expect(screen.queryByRole('button',{name:explicit})).toBeNull()
 fireEvent.click(screen.getByText('导出工作区备份'));await screen.findByRole('button',{name:explicit})
 fireEvent.click(screen.getByRole('button',{name:explicit}))
 await waitFor(()=>expect(screen.getByRole('status').textContent).toBe('保存失败'))
 expect(mock).toHaveBeenCalledTimes(3);expect(screen.queryByText('备份已生成')).toBeNull()
})

test('same-path profile rebind and A→B→A activation never retain old receipt or busy state',async()=>{
 const mock=vi.fn().mockResolvedValueOnce(blocked('receipt-old')).mockResolvedValueOnce(blocked('receipt-new'))
 vi.stubGlobal('fetch',mock)
 const view=render(<Backup {...props}/>);fireEvent.click(screen.getByText('导出工作区备份'))
 await screen.findByRole('button',{name:explicit})
 view.rerender(<Backup {...props} profileInstanceId="profile-2" activationEpoch={2}/>)
 expect(screen.queryByRole('button',{name:explicit})).toBeNull()
 expect((screen.getByText('导出工作区备份') as HTMLButtonElement).disabled).toBe(false)
 view.rerender(<Backup {...props} activationEpoch={3}/>)
 expect(screen.queryByRole('button',{name:explicit})).toBeNull()
 fireEvent.click(screen.getByText('导出工作区备份'));await screen.findByRole('button',{name:explicit})
 expect(mock).toHaveBeenCalledTimes(2)
 expect(mock.mock.calls.every(c=>c[1].headers['X-Managed-Exclusion-Receipt']===undefined)).toBe(true)
})
test('late old-scope 409 aborts, cannot disclose receipt or leave new workspace busy',async()=>{
 let resolveOld:(response:Response)=>void=()=>{}
 const mock=vi.fn().mockImplementationOnce(()=>new Promise<Response>(resolve=>resolveOld=resolve)).mockResolvedValueOnce(blocked('receipt-fresh'))
 vi.stubGlobal('fetch',mock)
 const view=render(<Backup {...props}/>);fireEvent.click(screen.getByText('导出工作区备份'))
 await waitFor(()=>expect(mock).toHaveBeenCalledTimes(1))
 const oldSignal=mock.mock.calls[0][1].signal as AbortSignal
 view.rerender(<Backup {...props} activationEpoch={2}/>)
 expect(oldSignal.aborted).toBe(true)
 await act(async()=>{resolveOld(blocked('old-secret-receipt'))})
 expect(screen.queryByRole('button',{name:explicit})).toBeNull()
 expect((screen.getByText('导出工作区备份') as HTMLButtonElement).disabled).toBe(false)
 fireEvent.click(screen.getByText('导出工作区备份'));await screen.findByRole('button',{name:explicit})
 expect(mock).toHaveBeenCalledTimes(2)
})
test.each([undefined,'bad receipt\n'])('missing or malformed receipt fails closed %s',async receiptValue=>{
 const mock=vi.fn().mockResolvedValueOnce(Response.json({detail:{code:'managed-snapshots-excluded',exclusionReceipt:receiptValue,expiresInSeconds:300}},{status:409}))
 vi.stubGlobal('fetch',mock);open()
 await screen.findByText(/当前无法安全确认排除范围/)
 expect(screen.queryByRole('button',{name:explicit})).toBeNull();expect(mock).toHaveBeenCalledTimes(1)
})
test('no local bound identity cannot approve source-only backup',async()=>{
 const mock=vi.fn().mockResolvedValueOnce(blocked());vi.stubGlobal('fetch',mock)
 render(<Backup token="fixture" active workspacePath="E:/synthetic"/>);fireEvent.click(screen.getByText('导出工作区备份'))
 await screen.findByText(/当前无法安全确认排除范围/)
 expect(screen.queryByRole('button',{name:explicit})).toBeNull();expect(mock).toHaveBeenCalledTimes(1)
})
