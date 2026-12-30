import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {Chat} from './Chat'
import type {GuideSettings} from './GuideClient'
const path='C:/g2-isolated',token='fixture'
const profile:GuideSettings={mode:'local',model:'native-fixture',endpoint:'http://127.0.0.1:11434/v1',address:'',configured:true,persistent:true,connection:'ok',nativeTools:'supported',revision:1}
const domain={id:'builtin:domain',name:'课程建域',version:1,builtin:true,instructions:'先预览',capabilities:['inspect_scope','create_planet','create_knowledge','create_relation']}
const study={id:'builtin:study-plan',name:'学习计划',version:1,builtin:true,instructions:'仅检查范围，未开放正式写入',capabilities:['inspect_scope','draft_learning_plan']}
const capabilities=[{id:'inspect_scope',name:'检查任务范围',confirmation:'none',availableInC1:true},{id:'create_planet',name:'创建星球',confirmation:'required',availableInC4:true},{id:'create_knowledge',name:'收录知识',confirmation:'required',availableInC4:true},{id:'create_relation',name:'建立关系',confirmation:'required',availableInC3:true},{id:'draft_learning_plan',name:'草拟学习计划',confirmation:'required',availableInC1:false}]
const scope={id:'g2-parent',label:'G2 空白规划',galaxyIds:[],noteIds:[],parentId:null,remainingCalls:12,remainingInputChars:40000,model:profile.model,service:profile.endpoint}
const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}))
const change=(name:string,value:string)=>fireEvent.change(screen.getByLabelText(name,{exact:true}),{target:{value}})
afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear()})
test('AT05 natural short action discovers real relevant capability, zero provider until explicit scope/grant, then same native proposal; switching goal only inspects study scope',async()=>{
 const posts:{url:string;body:any}[]=[],reads:string[]=[],opened=vi.fn();let grant=false
 vi.stubGlobal('fetch',vi.fn(async(address:string,init?:RequestInit)=>{
  const pathName=new URL(address,'http://localhost').pathname,body=init?.body&&JSON.parse(String(init.body))
  if(init?.method&&init.method!=='GET')posts.push({url:pathName,body});else reads.push(pathName)
  if(pathName.endsWith('/journal/drafts/activate'))return Response.json({active:true,legacyAvailable:false})
  if(pathName.endsWith('/guide/settings'))return Response.json(profile)
  if(pathName.endsWith('/guide/skills'))return Response.json({skills:[domain,study],capabilities})
  if(pathName.endsWith('/guide/skills/builtin%3Adomain')||pathName.endsWith('/guide/skills/builtin:domain'))return Response.json(domain)
  if(pathName.endsWith('/guide/skills/builtin%3Astudy-plan')||pathName.endsWith('/guide/skills/builtin:study-plan'))return Response.json(study)
  if(pathName.endsWith('/library/policies'))return Response.json({revision:1,default:{read:'allow',send:'allow'},domains:[]})
  if(pathName.endsWith('/guide/scopes')||pathName.endsWith('/guide/scopes/'+scope.id))return Response.json({...scope,changeActions:grant?['domain']:[]})
  if(pathName.endsWith('/guide/scopes/'+scope.id+'/tools'))return Response.json({scopeId:scope.id,capabilities:[{id:'inspect_scope',name:'检查任务范围',available:true},{id:'search_sources',name:'限定范围检索',available:false},...(grant?[{id:'propose_domain',name:'生成建域候选',available:true}]:[])]})
  if(pathName.endsWith('/changes/scope-grant')){grant=body.allowed;return Response.json({scopeId:scope.id,active:grant,actions:grant?['domain']:[]})}
  if(pathName.endsWith('/guide/chat')){
   if(body.domainMode)return Response.json({reply:'合成实际建域候选',skill:{id:domain.id,version:1},followup:true,
    toolReceipt:{callId:'g2-native-domain',tool:'propose_domain',status:'preview-only',confirmationRequired:true,writesPerformed:0,skillId:domain.id,skillVersion:1,proposalId:'actual-g2-plan',version:1},
    domainProposal:{proposalId:'actual-g2-plan',version:1,mode:'domain',origin:'native',scopeId:scope.id}})
   if(body.skillId===study.id)return Response.json({reply:'实际检查范围，不创建计划',skill:{id:study.id,version:1},followup:true,toolReceipt:{callId:'g2-study-read',tool:'inspect_scope',status:'preview-only',confirmationRequired:true,writesPerformed:0}})
   return Response.json({reply:'缓存是高速存储。'})
  }
  if(pathName.endsWith('/api/usage'))return Response.json('')
  return Response.json([])
 }))
 render(<Chat path={path} token={token} bodies={[]} locate={()=>{}} scopedGuide onOpenDomain={opened}/>)
 await screen.findByText('本地兼容服务 · native-fixture')
 change('消息','建立CSAPP星球并收录高速缓存与虚拟内存')
 expect(screen.queryByRole('region',{name:'按需 Skill 推荐'})).toBeNull()
 click('发送');await screen.findByText(/请在 AI 服务配置中启用直接向导/)
 // S10 makes the first natural send open the scoped task authorization center.
 // Loading a particular Skill remains an explicit, separate knowledge workflow.
 expect(posts.filter(x=>x.url.endsWith('/guide/chat')||x.url.endsWith('/agent/actions/preview')||x.url.endsWith('/agent/grants'))).toHaveLength(0)
 fireEvent.click(screen.getByText('查看知识与已有任务',{exact:true}))
 const card=await screen.findByRole('region',{name:'按需 Skill 推荐'})
 expect(card.getAttribute('data-v2r-skill-recommendation')).toBe('domain')
 await within(card).findByRole('button',{name:'按需加载此 Skill'})
 expect([...card.querySelectorAll('[data-v2r-recommended-capability]')].map(e=>e.getAttribute('data-v2r-recommended-capability')).sort()).toEqual(['create_knowledge','create_planet','inspect_scope'])
 expect(posts.filter(x=>x.url.endsWith('/guide/chat'))).toHaveLength(0)
 fireEvent.click(within(card).getByRole('button',{name:'按需加载此 Skill'}))
 await screen.findByTestId('v2r-loaded-skill')
 expect((screen.getByLabelText('消息') as HTMLTextAreaElement).value).toContain('@Skill builtin:domain')
 expect(screen.queryByTestId('v2r-guide-propose-planet')).toBeNull()
 expect(screen.queryByTestId('v2r-guide-propose-changes')).toBeNull()
 const domainButton=()=>screen.getByTestId('v2r-guide-propose-domain') as HTMLButtonElement
 expect(domainButton().disabled).toBe(true);click('发送');await screen.findByText(/请先明确建立本次任务范围/)
 expect(posts.filter(x=>x.url.endsWith('/guide/chat'))).toHaveLength(0)
 // Switching the natural task before execution must unload the old Skill and
 // never reuse its selected declaration or action button for a different goal.
 change('消息','制定两周的 CSAPP 复习计划')
 await waitFor(()=>expect(screen.queryByTestId('v2r-loaded-skill')).toBeNull())
 expect(screen.getByRole('region',{name:'按需 Skill 推荐'}).getAttribute('data-v2r-skill-recommendation')).toBe('study')
 expect(screen.queryByTestId('v2r-guide-propose-domain')).toBeNull()
 expect(posts.filter(x=>x.url.endsWith('/guide/chat'))).toHaveLength(0)
 change('消息','建立CSAPP星球并收录高速缓存与虚拟内存')
 fireEvent.click(await screen.findByRole('button',{name:'按需加载此 Skill'}))
 await screen.findByTestId('v2r-loaded-skill')
 await screen.findByLabelText('任务名称');change('任务名称','G2 空白规划');fireEvent.click(screen.getByTestId('v2r-guide-empty-planning'));click('建立资料任务')
 await screen.findByTestId('v2r-guide-current-scope')
 expect(domainButton().disabled).toBe(true)
 await waitFor(()=>expect(reads.some(x=>x.endsWith('/guide/scopes/'+scope.id+'/tools'))).toBe(true))
 fireEvent.click(screen.getByText('建星与建域提案权限',{exact:true}));fireEvent.click(screen.getByTestId('v2r-guide-grant-domain'))
 await screen.findByText('已授权当前任务生成建星与建域候选')
 await waitFor(()=>expect(domainButton().disabled).toBe(false))
 fireEvent.click(domainButton());fireEvent.click(await screen.findByTestId('v2r-guide-open-domain'))
 expect(opened).toHaveBeenCalledWith({proposalId:'actual-g2-plan',initialMode:'domain'})
 const first=posts.filter(x=>x.url.endsWith('/guide/chat'))
 expect(first).toHaveLength(1);expect(first[0].body).toMatchObject({path,scopeId:scope.id,skillId:domain.id,skillVersion:1,domainMode:'domain',memories:[]})
 expect(first[0].body).not.toHaveProperty('materialGrant');expect(posts.some(x=>x.url.includes('/api/v2/domain/')||x.url==='/api/bodies')).toBe(false)
 change('消息','制定两周的 CSAPP 复习计划')
 click('工具与设置')
 const studyCard=await screen.findByRole('region',{name:'按需 Skill 推荐'})
 expect(studyCard.getAttribute('data-v2r-skill-recommendation')).toBe('study')
 fireEvent.click(await within(studyCard).findByRole('button',{name:'按需加载此 Skill'}))
 await screen.findByTestId('v2r-guide-study-boundary')
 expect(screen.queryByTestId('v2r-guide-propose-domain')).toBeNull()
 expect([...studyCard.querySelectorAll('[data-v2r-recommended-capability]')].map(e=>e.getAttribute('data-v2r-recommended-capability')).sort()).toEqual(['draft_learning_plan','inspect_scope'])
 click('发送');await screen.findByText(/只读工具回执：inspect_scope/)
 const second=posts.filter(x=>x.url.endsWith('/guide/chat'))
 expect(second[1].body).toMatchObject({scopeId:scope.id,skillId:study.id,skillVersion:1})
 expect(second[1].body).not.toHaveProperty('domainMode');expect(second[1].body).not.toHaveProperty('proposalMode')
 change('消息','什么是高速缓存？')
 expect(screen.queryByRole('region',{name:'按需 Skill 推荐'})).toBeNull()
 click('发送');await screen.findByText('缓存是高速存储。')
 const third=posts.filter(x=>x.url.endsWith('/guide/chat'));expect(third).toHaveLength(3);expect(third[2].body).not.toHaveProperty('skillId')
 expect(posts.filter(x=>x.url.endsWith('/agent/actions/preview')||x.url.endsWith('/agent/grants'))).toHaveLength(0)
})
