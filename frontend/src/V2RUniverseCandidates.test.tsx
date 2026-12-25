import {afterEach,expect,test,vi} from 'vitest'
import {act,cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import UniverseScene from './V2RUniverseScene'
import type {SceneBody} from './V2RSceneModel'
import type {NavigationSnapshot} from './V2RNavigationClient'
import type {KnowledgePlot} from './V2RSurfaceClient'
import type {C5Item,C5Task} from './C5Client'

// CPU DOM/read-contract coverage only; no successful renderer or draw is faked.
vi.mock('three',async importOriginal=>{
 const actual=await importOriginal<typeof import('three')>()
 return {...actual,WebGLRenderer:class{constructor(){throw Error('No WebGL2 in CPU test')}}}
})
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
const galaxy=(id:string,name:string,x:number):SceneBody=>({id,name,parent:'',kind:'星系',x,y:42,color:'#99bbcc'})
const g1=galaxy('g1','真实计算机',25),g2=galaxy('g2','真实数学',75)
const planet=(id:string,parent:string):SceneBody=>({...galaxy(id,id,50),parent,kind:'天体',celestial:'行星'})
const p1=planet('p1',g1.id),p2=planet('p2',g2.id),bodies=[g1,g2,p1,p2]
const plot=(id:string,noteId:string,planetId:string):KnowledgePlot=>({id:'plot:'+id,knowledgeId:id,noteId,sourceNoteId:noteId,noteIds:[noteId],planetId,regionId:'r',cityId:'c',districtId:'d',x:0,z:0,name:id,status:'pending',stage:0,sourceMissing:false,recipe:{version:1,artRevision:2,seed:2,archetype:'arcade',style:'jade'}})
const navigation:NavigationSnapshot={workspaceId:'actual workspace',revision:1,planets:[p1,p2],plots:[plot('ka','na','p1'),plot('kb','nb','p2')],links:[{id:'formal-real',node:'ka',target:'kb',kind:'应用'}],references:[],routes:[]}
const item=(id:string,kind:C5Item['kind'],binding?:string):C5Item=>({id,kind,binding,title:id,reason:'候选',dependsOn:[],branchId:'branch',evidence:[],matches:[],status:'candidate'})
const task=(id:string,status:C5Task['status']='ready'):C5Task=>({id,status,version:1,scopeId:'scope',skillId:'analysis',skillVersion:1,mode:'analogy',branches:[],items:[item('a','knowledge','na'),item('b','knowledge','nb'),{...item('edge','analogy'),sourceId:'a',targetId:'b'}],missing:[]})
const json=(value:unknown,status=200)=>new Response(JSON.stringify(value),{status,headers:{'Content-Type':'application/json'}})
function setup(){
 const queued:{path:string;token:string|null;signal:AbortSignal;finish:(r:Response)=>void}[]=[]
 vi.stubGlobal('fetch',vi.fn((raw:string,init?:RequestInit)=>{
  const url=new URL(raw,'http://127.0.0.1/');if(url.pathname==='/api/v2/surface/navigation')return Promise.resolve(json({...navigation,workspaceId:url.searchParams.get('path')}))
  if(url.pathname==='/api/v2/analysis/tasks')return new Promise<Response>(finish=>queued.push({path:url.searchParams.get('path')!,token:new Headers(init?.headers).get('X-Session'),signal:init!.signal!,finish}))
  throw Error('Unexpected request '+raw)
 }))
 const onClose=vi.fn(),props={bodies,onClose,workspacePath:'C:/isolated/a',token:'session-a'}
 return {queued,props,...render(<UniverseScene {...props}/>)}
}
const panel=()=>screen.getByTestId('v2r-orbit-candidates')
const toggle=()=>fireEvent.click(screen.getByTestId('v2r-orbit-candidate-toggle'))
const state=()=>panel().getAttribute('data-candidate-status')
const row=()=>panel().querySelector('[data-candidate-orbit-id]')?.getAttribute('data-candidate-orbit-id')
const noFakeEmpty=()=>expect(panel().textContent).not.toContain('当前视角无可分辨')
async function finish(q:ReturnType<typeof setup>['queued'][number],rows:unknown,status=200){await act(async()=>q.finish(json(rows,status)))}

test('actual universe candidate checkbox keeps the same authorized read and stable row throughout fast single-layer switches',async()=>{
 const {queued,container}=setup()
 await screen.findByTestId('v2r-orbit-candidate-toggle');expect(queued).toHaveLength(1)
 const before=Array.from(container.querySelectorAll('[data-scene-x]')).map(x=>[x.getAttribute('data-projection-id'),x.getAttribute('data-scene-x'),x.getAttribute('data-scene-y'),x.getAttribute('data-scene-z')])
 toggle();expect(state()).toBe('loading');expect(panel().getAttribute('aria-busy')).toBe('true');expect(row()).toBeUndefined();noFakeEmpty()
 await finish(queued[0],[task('current')]);await waitFor(()=>expect(row()).toBe('c5:current:edge'));expect(state()).toBe('ready')
 expect(container.querySelector('[data-orbit-route-id="formal-real"]')).toBeTruthy()
 fireEvent.click(screen.getByRole('checkbox',{name:'显示正式航道'}));expect(container.querySelector('[data-orbit-route-id]')).toBeNull()
 for(let i=0;i<5;i++){
  toggle();expect(screen.queryByTestId('v2r-orbit-candidates')).toBeNull();toggle();expect(state()).toBe('ready');expect(row()).toBe('c5:current:edge');noFakeEmpty()
 }
 expect(queued).toHaveLength(1)
 expect(within(panel()).getAllByRole('button').map(b=>b.textContent)).toEqual(['刷新候选'])
 expect(Array.from(container.querySelectorAll('[data-scene-x]')).map(x=>[x.getAttribute('data-projection-id'),x.getAttribute('data-scene-x'),x.getAttribute('data-scene-y'),x.getAttribute('data-scene-z')])).toEqual(before)
})

test('refresh, revoke and guide return fail closed; superseded late data never becomes a ready empty or old path',async()=>{
 const {queued,props,rerender,container}=setup();await screen.findByTestId('v2r-orbit-candidate-toggle');toggle()
 await finish(queued[0],[task('original')]);expect(row()).toBe('c5:original:edge')
 const refresh=()=>fireEvent.click(within(panel()).getByRole('button',{name:'刷新候选'}))
 refresh();expect(state()).toBe('loading');expect(row()).toBeUndefined();noFakeEmpty()
 refresh();expect(queued).toHaveLength(3);expect(queued[1].signal.aborted).toBe(true)
 await finish(queued[1],[task('late-private')]);expect(state()).toBe('loading');expect(row()).toBeUndefined();noFakeEmpty()
 await finish(queued[2],[task('original','invalidated')]);expect(state()).toBe('ready');expect(row()).toBeUndefined();expect(panel().textContent).toContain('当前视角无可分辨')
 expect(container.querySelector('[data-orbit-route-id="formal-real"]')).toBeTruthy()
 refresh();await finish(queued[3],{detail:'scope revoked'},403);expect(state()).toBe('error');expect(row()).toBeUndefined();noFakeEmpty()
 refresh();await finish(queued[4],[task('newly-authorized')]);expect(row()).toBe('c5:newly-authorized:edge')
 rerender(<UniverseScene {...props} guideOverlayActive/>);expect(state()).toBe('suspended');expect(row()).toBeUndefined();noFakeEmpty()
 rerender(<UniverseScene {...props} guideOverlayActive={false}/>);expect(state()).toBe('loading');expect(row()).toBeUndefined();noFakeEmpty()
 await finish(queued[5],[]);expect(state()).toBe('ready');expect(row()).toBeUndefined()
})

test('different workspace or session identity instantly removes prior routes and late owner response, including A→B→A',async()=>{
 const {queued,props,rerender}=setup();await screen.findByTestId('v2r-orbit-candidate-toggle');toggle();await finish(queued[0],[task('owner-a')]);expect(row()).toBe('c5:owner-a:edge')
 fireEvent.click(within(panel()).getByRole('button',{name:'刷新候选'}));expect(queued).toHaveLength(2)
 rerender(<UniverseScene {...props} workspacePath='C:/isolated/b' token='session-b'/>);expect(screen.queryByText(/真实计算机 ··· 真实数学/)).toBeNull()
 await screen.findByTestId('v2r-orbit-candidate-toggle');expect(queued.map(q=>[q.path,q.token]).at(-1)).toEqual(['C:/isolated/b','session-b']);expect(state()).toBe('loading');expect(queued[1].signal.aborted).toBe(true)
 rerender(<UniverseScene {...props}/>);await screen.findByTestId('v2r-orbit-candidate-toggle');expect(queued).toHaveLength(4);expect(queued[2].signal.aborted).toBe(true)
 await finish(queued[1],[task('late-a')]);await finish(queued[2],[task('late-b')]);expect(state()).toBe('loading');expect(row()).toBeUndefined();noFakeEmpty()
 await finish(queued[3],[task('current-a')]);expect(state()).toBe('ready');expect(row()).toBe('c5:current-a:edge')
 rerender(<UniverseScene {...props} token='session-new'/>);await screen.findByTestId('v2r-orbit-candidate-toggle');expect(queued[4].token).toBe('session-new');expect(state()).toBe('loading');expect(row()).toBeUndefined()
 await finish(queued[4],[task('new-session')]);expect(row()).toBe('c5:new-session:edge')
})
test('focus after another permission surface invalidates the read before an explicit server-validated empty result',async()=>{
 const {queued}=setup();await screen.findByTestId('v2r-orbit-candidate-toggle');toggle();await finish(queued[0],[task('visible')]);expect(row()).toBe('c5:visible:edge')
 const hidden=vi.spyOn(document,'hidden','get').mockReturnValue(false)
 try{
  act(()=>window.dispatchEvent(new Event('focus')));expect(queued).toHaveLength(2);expect(state()).toBe('loading');expect(row()).toBeUndefined();noFakeEmpty()
  await finish(queued[1],[]);expect(state()).toBe('ready');expect(row()).toBeUndefined()
 }finally{hidden.mockRestore()}
})