import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import {Chat} from './Chat'
afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear()})
test('unknown price keeps actual retained cap visible and refuses enable without reissuing calls',async()=>{
 let cap:number|null=null,enable=0,statusReads=0,configured=false;const sent:any[]=[]
 const profile=()=>({mode:configured?'local':'skip',directManaged:cap!==null,directEnabled:false,directFeeCap:cap,model:'fixture',address:'https://example.invalid/v1',endpoint:'http://127.0.0.1:11434/v1',configured,persistent:true,revision:configured?2:1,connection:'ok',nativeTools:'untested'})
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{const route=new URL(input,'http://localhost').pathname;const req=init?.body?JSON.parse(String(init.body)):null
  if(route.endsWith('/guide/settings')){if(init?.method==='PUT')configured=true;else statusReads++;return Response.json(profile())}
  if(route.endsWith('/grants/direct/status'))return Response.json({grant:null,scope:null})
  if(route.endsWith('/grants/direct/enable')){enable++;sent.push(req);cap=50;return Response.json({detail:'该服务没有配置可核算的单次价格，不能保证你设置的金额上限；已保留上限，未发起调用。'},{status:429})}
  if(route.endsWith('/journal/drafts/activate'))return Response.json({active:true,legacyAvailable:false})
  if(route.endsWith('/guide/skills'))return Response.json({skills:[],capabilities:[]})
  if(route.endsWith('/api/usage'))return Response.json('')
  return Response.json([])
 }))
 render(<Chat token="t" path="D:/synthetic" workspaceIdentity="fixture" scopedGuide locate={()=>{}}/>)
 fireEvent.click(screen.getByRole('button',{name:'工具与设置'}));fireEvent.click(await screen.findByRole('button',{name:'配置 AI'}))
 fireEvent.click(screen.getByRole('button',{name:'本地兼容服务'}));fireEvent.change(screen.getByLabelText('服务地址'),{target:{value:'http://127.0.0.1:11434/v1'}});fireEvent.change(screen.getByLabelText('模型名称'),{target:{value:'fixture'}})
 fireEvent.click(screen.getByText('高级：费用与安全预算'));const fee=screen.getByLabelText<HTMLInputElement>('累计费用上限（分，可选）');fireEvent.change(fee,{target:{value:'50'}})
 fireEvent.click(screen.getByRole('button',{name:/启用直接向导/}))
 await screen.findByText(/不能保证你设置的金额上限/)
 await waitFor(()=>expect(fee.value).toBe('50'));expect(enable).toBe(1);expect(sent[0].maxFeeCents).toBe(50);expect(statusReads).toBeGreaterThan(1)
 expect(screen.getByRole<HTMLButtonElement>('button',{name:'发送'}).disabled).toBe(true)
})
