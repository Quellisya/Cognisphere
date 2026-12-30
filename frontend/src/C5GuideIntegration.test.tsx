import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,within} from '@testing-library/react'
import {Chat} from './Chat'
import type {GuideSettings} from './GuideClient'
import type {Body} from './BodyEditor'
const path='C:/c5-isolated',token='session'
const bodies:Body[]=[{id:'g',name:'计算机系统',parent:'',kind:'星系',x:25,y:40,color:'#99bbcc'}]
const profile:GuideSettings={mode:'local',model:'stub',endpoint:'http://127.0.0.1:11434/v1',address:'',configured:true,persistent:false,connection:'ok',nativeTools:'supported',revision:1}
const skill={id:'builtin:analysis',name:'候选分析',version:1,builtin:true,instructions:'候选协调',capabilities:['inspect_scope','analyze_candidates']}
const scope={id:'parent',label:'章节分析',galaxyIds:['g'],noteIds:[],parentId:null,remainingCalls:8,remainingInputChars:20000,model:'stub',service:profile.endpoint}
afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear()})
test('an explicitly loaded analysis Skill opens same real parent scope and preserves unsent prompt without dispatching model or mutation',async()=>{
 let draft={revision:0,prompt:'按章节补齐缓存',suggestions:[]}
 const calls:string[]=[],onOpenAnalysis=vi.fn()
 vi.stubGlobal('fetch',vi.fn(async(url:string,init?:RequestInit)=>{
  const route=new URL(url,'http://localhost').pathname;calls.push(route)
  if(route.endsWith('/guide/settings'))return Response.json(profile)
  if(route.endsWith('/guide/state'))return Response.json(draft)
  if(route.endsWith('/guide/draft')){draft={...draft,revision:draft.revision+1,prompt:JSON.parse(String(init?.body)).prompt};return Response.json(draft)}
  if(route.endsWith('/guide/skills'))return Response.json({skills:[skill],capabilities:[{id:'analyze_candidates',availableInC5:true}]})
  if(route.includes('/guide/skills/'))return Response.json(skill)
  if(route.endsWith('/library/policies'))return Response.json({revision:1,default:{read:'allow',send:'allow'},domains:[]})
  if(route.endsWith('/guide/scopes')||route.endsWith('/guide/scopes/'+scope.id))return Response.json(scope)
  return Response.json([])
 }))
 render(<Chat path={path} token={token} bodies={bodies} locate={()=>{}} scopedGuide onOpenAnalysis={onOpenAnalysis}/>)
 await screen.findByText('本地兼容服务 · stub')
 fireEvent.click(screen.getByRole('button',{name:'工具与设置'}))
 fireEvent.click(screen.getByText('Skill 工作流',{exact:true}))
 fireEvent.click(await within(await screen.findByRole('group',{name:'可用 Skills'})).findByRole('button',{name:/候选分析/}))
 fireEvent.click(await screen.findByRole('button',{name:'在对话中 @Skill'}))
 const trigger=()=>screen.getByTestId('v2r-guide-open-analysis') as HTMLButtonElement
 expect(trigger().disabled).toBe(true)
 fireEvent.click(screen.getByText('资料、权限与预算',{exact:true}))
 fireEvent.change(await screen.findByLabelText('任务名称'),{target:{value:'章节分析'}})
 fireEvent.click(screen.getByLabelText('计算机系统',{exact:true}));fireEvent.click(screen.getByRole('button',{name:'建立资料任务'}))
 await screen.findByTestId('v2r-guide-current-scope')
 expect(trigger().disabled).toBe(false)
 const original=(screen.getByLabelText('消息') as HTMLTextAreaElement).value
 fireEvent.click(trigger())
 expect(onOpenAnalysis).toHaveBeenCalledWith({scopeId:scope.id,skillId:skill.id,skillVersion:1,initialPrompt:original,initialMode:'chapters'})
 expect((screen.getByLabelText('消息') as HTMLTextAreaElement).value).toBe(original)
 expect(calls.some(r=>r.includes('/analysis')||r.endsWith('/guide/chat')||r==='/api/bodies')).toBe(false)
})
