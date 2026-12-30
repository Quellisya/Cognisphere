import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {Sharing} from './Sharing'
import type {Body} from './BodyEditor'
const identity={workspaceId:'synthetic-public-workspace',profileInstanceId:'synthetic-public-profile'},path='public-fixture',token='local-session'
const bodies:Body[]=[
 {id:'private-galaxy',name:'sk-private_fixture_2026',kind:'星系',parent:'',x:13,y:17,color:'#88ccff'},
 {id:'private-a',name:'Planet A',kind:'天体',parent:'private-galaxy',x:23,y:42,color:'#de99ff',celestial:'行星',visualType:'arid-sandstone',environmentRecipe:{version:1,visualType:'arid-sandstone',seed:555}},
 {id:'private-b',name:'Planet B',kind:'天体',parent:'private-galaxy',x:54,y:38,color:'#ffbb55',celestial:'行星'},
 {id:'private-archived',name:'Archived secret',kind:'天体',parent:'private-galaxy',x:22,y:55,color:'#88ccff',archived:true}
]
type Call={url:string;body:Record<string,any>}
function fixture({mismatch=false,stale=false}={}){
 const calls:Call[]=[],written:Blob[]=[]
 HTMLDialogElement.prototype.showModal=function(){this.open=true}
 HTMLDialogElement.prototype.close=function(){this.open=false;this.dispatchEvent(new Event('close'))}
 Object.defineProperty(window,'showSaveFilePicker',{configurable:true,value:vi.fn(async()=>({createWritable:async()=>({write:async(blob:Blob)=>written.push(blob),close:async()=>{},abort:async()=>{}})}))})
 let latest:Record<string,any>={},latestToken=''
 vi.stubGlobal('fetch',vi.fn(async(url:string,init?:RequestInit)=>{
  const body=JSON.parse(String(init?.body??'{}'));calls.push({url,body})
  if(url.endsWith('/catalog'))return Response.json({...identity,resources:[],routes:[],relations:[]})
  if(url.endsWith('/preview-export')){
   const name=body.rename['private-galaxy']??'公开节点 1',families=body.familyIds??[],related=body.relations??[],attachments=body.attachments??[]
   latest={format:'cognisphere.public.v3',nodes:[{id:'1',name,parent:'',kind:'星系'},{id:'2',name:'Planet A',parent:'1',kind:'天体',...(families.includes('private-a')?{family:'arid-sandstone'}:{})},{id:'3',name:'Planet B',parent:'1',kind:'天体'}],resources:[],routes:[],attachments:attachments.map((a:any)=>({node:'2',name:a.name,mediaType:'image/png',kind:'metadata-only'})),relations:related.map(()=>({source:'2',target:'3',kind:'应用'}))}
   latestToken='preview-'+calls.length
   return Response.json({...identity,previewToken:latestToken,package:latest,content:JSON.stringify(latest,null,2),canConfirm:!!body.rename['private-galaxy'],issues:body.rename['private-galaxy']?[]:[{id:'private-galaxy',code:'name',message:'敏感名称必须匿名替换'}],
    items:[{id:'private-galaxy',name,publicId:'1'},{id:'private-a',name:'Planet A',publicId:'2'},{id:'private-b',name:'Planet B',publicId:'3'}],
    familyOptions:[{id:'private-a',family:'arid-sandstone',label:'干旱沙岩'}],relationOptions:[{id:'private-link',kind:'应用',sourceIds:['private-a'],targetIds:['private-b'],origin:'confirmed-reference'}],relationOptionsTotal:1,
    excluded:{personalNotes:2,aiNotes:1,attachments:1,tags:null,tagsAvailable:false,tagNotice:'当前无独立标签存储',credentials:true,attachmentDetails:[{id:'allowed-attachment',name:'PRIVATE_FILENAME.png',reason:'私有原件不导出',nodeIds:['private-a'],shareEligible:true},{id:'strict-attachment',name:'STRICT_FILE.png',reason:'严格本地',nodeIds:['private-a'],shareEligible:false}]},routeSemantics:'非正式知识关系，仅公开参考'})
  }
  if(url.endsWith('/confirm-export')){if(stale)return Response.json({detail:'公开预览或实际来源已变化，请重新确认'},{status:409});expect(body.previewToken).toBe(latestToken);return Response.json(mismatch?{...latest,nodes:latest.nodes.map((n:any)=>({...n,name:'TAMPERED'}))}:latest)}
  if(url.endsWith('/cancel-export'))return Response.json({...identity,cancelled:true})
  return new Response(null,{status:404})
 }))
 return {calls,written}
}
const button=(name:string)=>screen.getByRole('button',{name})
async function open(){render(<Sharing path={path} token={token} bodies={bodies}/>);fireEvent.click(button('公开模板'));await waitFor(()=>expect((screen.getByLabelText('sk-private_fixture_2026') as HTMLInputElement).disabled).toBe(false));fireEvent.click(screen.getByLabelText('sk-private_fixture_2026'));fireEvent.click(button('预览公开内容'));await screen.findByTestId('v2r-public-preview')}
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
test('blocked sensitive name can be anonymized locally; explicit real family and typed relation, selected metadata; byte identical file',async()=>{
 const {calls,written}=fixture();await open()
 expect(screen.queryByLabelText('Archived secret')).toBeNull()
 expect((button('确认并下载公开模板') as HTMLButtonElement).disabled).toBe(true)
 fireEvent.click(within(screen.getByTestId('v2r-public-preview').querySelector('[data-public-source-id="private-galaxy"]') as HTMLElement).getByRole('button',{name:'替换为中性名称'}))
 fireEvent.click(screen.getByLabelText(/包含已知环境族 · 干旱沙岩/))
 fireEvent.click(screen.getByText(/选择实际公开关系参考/));fireEvent.click(button('加入关系参考'))
 fireEvent.click(screen.getByText('核对排除的附件',{exact:true}));const strict=screen.getByText('STRICT_FILE.png · 严格本地').closest('li')!
 expect(within(strict).queryByRole('button')).toBeNull()
 fireEvent.change(screen.getByLabelText('公开附件名称 · PRIVATE_FILENAME.png'),{target:{value:'公开图表'}})
 fireEvent.click(button('加入附件元数据（不含原件）'))
 expect((button('确认并下载公开模板') as HTMLButtonElement).disabled).toBe(true)
 fireEvent.click(button('预览公开内容'));await waitFor(()=>expect((button('确认并下载公开模板') as HTMLButtonElement).disabled).toBe(false))
 const publicText=screen.getByTestId('v2r-public-json').textContent??''
 expect(publicText).toContain('arid-sandstone');expect(publicText).toContain('公开图表');expect(publicText).toContain('应用')
 for(const hidden of ['private-galaxy','private-link','PRIVATE_FILENAME','STRICT_FILE','seed','sk-private_fixture_2026'])expect(publicText).not.toContain(hidden)
 expect(calls.filter(c=>c.url.endsWith('/confirm-export'))).toHaveLength(0)
 fireEvent.click(button('确认并下载公开模板'));await screen.findByText('已导出确认的公开副本，原工作区未修改。')
 expect(written).toHaveLength(1);const reader=new FileReader();const bytes=await new Promise<string>((resolve,reject)=>{reader.onload=()=>resolve(String(reader.result));reader.onerror=reject;reader.readAsText(written[0])});expect(bytes).toBe(publicText)
 const approved=calls.find(c=>c.url.endsWith('/confirm-export'))!.body
 expect(approved.expectedProfileInstanceId).toBe(identity.profileInstanceId);expect(approved.familyIds).toEqual(['private-a']);expect(approved.relations).toEqual([{id:'private-link',sourceId:'private-a',targetId:'private-b'}])
})
test('cancel revokes actual preview capability and emits no file; no stale confirmation',async()=>{
 const {calls,written}=fixture();await open();fireEvent.click(button('取消导出'));await waitFor(()=>expect(calls.some(c=>c.url.endsWith('/cancel-export'))).toBe(true))
 expect(screen.queryByTestId('v2r-public-preview')).toBeNull();expect(written).toHaveLength(0);expect(calls.some(c=>c.url.endsWith('/confirm-export'))).toBe(false)
})
test.each([{mismatch:true},{stale:true}])('stale or unequal server result never writes artifact %o',async options=>{
 const {written}=fixture(options);await open();fireEvent.click(within(screen.getByTestId('v2r-public-preview').querySelector('[data-public-source-id="private-galaxy"]') as HTMLElement).getByRole('button',{name:'替换为中性名称'}))
 fireEvent.click(button('预览公开内容'));await waitFor(()=>expect((button('确认并下载公开模板') as HTMLButtonElement).disabled).toBe(false))
 fireEvent.click(button('确认并下载公开模板'));await screen.findByRole('alert');expect(written).toHaveLength(0);expect((button('确认并下载公开模板') as HTMLButtonElement).disabled).toBe(true)
})
