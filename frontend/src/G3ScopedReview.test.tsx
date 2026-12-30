import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,render,screen,fireEvent,waitFor} from '@testing-library/react'
import {Echoes} from './Echoes'
const unit={id:'due',scope:'缓存',dimension:'理解',question:'为何有局部性？',standard:'说明空间局部性',minutes:2,cycle:'cy',dates:['2026-12-21'],prediction:null}
const queue={states:{cache:{level:2,items:[{id:'due',body_id:'k',scope:'缓存',dimension:'理解',risk:2,due:true,level:2}]}},trust:[],future:0,upcoming:null,intervals:[1,3],due:[unit]}
const local={mode:'local',configured:true,endpoint:'http://127.0.0.1:6010/v1',model:'current-profile'}
afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear()})
function fixture(mode:'local'|'online'){
 const writes:{pathname:string;body:Record<string,unknown>}[]=[],profileReads:string[]=[]
 vi.stubGlobal('fetch',async(input:RequestInfo|URL,init?:RequestInit)=>{const url=new URL(String(input),'http://localhost');if(url.pathname==='/api/v1/echoes')return Response.json(queue);if(url.pathname==='/api/v1/goals')return Response.json([]);if(url.pathname==='/api/v2/guide/settings'){profileReads.push(url.searchParams.get('path')||'');return Response.json({...local,mode})};if(init?.method==='POST'){writes.push({pathname:url.pathname,body:JSON.parse(String(init.body))});return Response.json({event:{result:'独立正确',stage:1,days:3,reason:'真实合成'},queue:{...queue,due:[]}})}return Response.json({})})
 return {writes,profileReads}
}
test('G3 review uses freshly checked actual local workspace profile and never stale browser model, only commits on explicit response',async()=>{
 const {writes,profileReads}=fixture('local');localStorage.setItem('ai-address','http://127.0.0.1:7777');render(<Echoes token="t" workspacePath="w" scopedProfile bodies={[]}/>);const answer=await screen.findByLabelText('复习回答');fireEvent.change(answer,{target:{value:'局部性来自连续内存访问'}});const submit=screen.getByRole('button',{name:'确认复习评分'});await waitFor(()=>expect(submit).toHaveProperty('disabled',false));expect(writes).toHaveLength(0);fireEvent.click(submit);await waitFor(()=>expect(writes).toHaveLength(1));expect(writes[0]).toMatchObject({pathname:'/api/v1/echoes/due',body:{cycle:'cy',answer:'局部性来自连续内存访问',endpoint:local.endpoint,model:local.model}});expect(profileReads).toEqual(['w','w'])
})
test('G3 online-only guide cannot silently make a legacy local review model call',async()=>{
 const {writes}=fixture('online');render(<Echoes token="t" workspacePath="w" scopedProfile bodies={[]}/>);const answer=await screen.findByLabelText('复习回答');fireEvent.change(answer,{target:{value:'用户回答'}});expect(screen.getByRole('button',{name:'确认复习评分'})).toHaveProperty('disabled',true);expect(await screen.findByText(/本阶段复习核验使用当前工作区已配置的本地兼容模型/)).toBeTruthy();expect(writes).toHaveLength(0)
})
