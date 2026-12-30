// @vitest-environment jsdom
import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {Backup} from './Backup'
vi.mock('./Display',()=>({useText:()=> (s:string)=>s}))
vi.mock('./WorkspacePicker',()=>({useLocation:()=>({path:'',managed:false})}))
vi.mock('./saveFile',()=>({saveError:'保存失败',saveFile:async(_name:string,make:()=>Promise<Blob>)=>{await make();return true}}))
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
const ct={celestialTags:2,celestialTagBodies:1,celestialTagStates:1,celestialTagImportBindings:3}
const response=(v:number,counts:unknown)=>({format:'cognisphere.backup.v'+v,packageSha256:'a'.repeat(64),counts,restores:['恢复数据'],notRestored:['不恢复权限'],data:'QQ==',workspaceId:'w',destination:'/safe/copy',previewToken:'preview'})
function setup(v:number,counts:unknown){
 vi.stubGlobal('fetch',vi.fn(async()=>Response.json(response(v,counts))))
 render(<Backup token="fixture" active/>);fireEvent.click(screen.getByText('备份与迁移'))
}
test.each([[1,{},false],[2,{},true],[3,ct,true],[3,{...ct,celestialTags:-1},false],[4,ct,false]] as const)('validates modern export version %i',async(v,counts,pass)=>{
 setup(v,counts);fireEvent.click(screen.getByText('导出工作区备份'))
 await waitFor(()=>expect(screen.getByRole('status').textContent).toBe(pass?'备份已生成':'保存失败'))
 expect(screen.queryByText('天体私有标签')!==null).toBe(pass&&v===3)
})
test.each([[1,{},true],[2,{},true],[3,ct,true],[3,{},false],[4,ct,false]] as const)('previews supported data-only restore %i',async(v,counts,pass)=>{
 setup(v,counts);fireEvent.change(screen.getByLabelText('备份文件'),{target:{files:[new File([''], 'pkg.zip')]}})
 fireEvent.change(screen.getByLabelText('新工作区名称'),{target:{value:'copy'}})
 fireEvent.change(screen.getByLabelText('或手动填写现有父目录'),{target:{value:'/safe'}})
 fireEvent.click(screen.getByText('查看恢复预览'))
 if(pass){await screen.findByTestId('f1-restore-preview');expect(screen.queryByText('标签导入去重记录')!==null).toBe(v===3)}
 else await waitFor(()=>expect(screen.getByRole('status').textContent).toContain('操作失败'))
})
