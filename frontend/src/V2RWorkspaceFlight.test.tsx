import {afterEach,beforeEach,expect,test,vi} from 'vitest'
import {act,cleanup,render,screen,waitFor} from '@testing-library/react'
import {WorkspaceFlight} from './V2RWorkspaceFlight'
import type {SceneBody} from './V2RSceneModel'
import type {NavigationSnapshot} from './V2RNavigationClient'
import type {SurfaceView} from './V2RSurfaceClient'

const calls=vi.hoisted(()=>({readSurface:vi.fn(),readNavigation:vi.fn(),scene:vi.fn()}))
vi.mock('./V2RSurfaceClient',()=>({readSurface:calls.readSurface}))
vi.mock('./V2RNavigationClient',()=>({readNavigation:calls.readNavigation}))
vi.mock('./V2RSurfacePanels',()=>({MovePlotDialog:()=>null}))
vi.mock('./V2RFlightScene',()=>({default:(props:{plots?:SurfaceView['plots'];navigation?:NavigationSnapshot})=>{
  calls.scene(props)
  return <div data-testid="flight-contract-only">{props.plots?.map(p=>p.name).join(',')??'未读取地块'} · {props.navigation?.workspaceId??'未读取导航'}</div>
}}))

const planet:SceneBody={id:'shared-id',kind:'天体',celestial:'行星',name:'测试同名星球',parent:'galaxy',x:35,y:60,color:'#88ccff',
  environmentRecipe:{version:1,visualType:'wetland-archipelago',seed:66731}}
const startDirection:[number,number,number]=[0,1,0]
const surface=(name:string):SurfaceView=>({planetId:planet.id,revision:name,links:[],unplaced:[],plots:[{
  id:'plot:'+name,knowledgeId:'knowledge:'+name,sourceNoteId:'note:'+name,noteId:'note:'+name,noteIds:['note:'+name],
  name,planetId:planet.id,regionId:'r',cityId:'c',districtId:'d',x:12,z:24,status:'pending',stage:0,sourceMissing:false,
  recipe:{version:1,artRevision:2,seed:2,archetype:'arcade',style:'jade'},
}]})
const navigation=(workspaceId:string):NavigationSnapshot=>({workspaceId,revision:1,planets:[],plots:[],links:[],references:[],routes:[]})
const deferred=<T,>()=>{
  let resolve!:(value:T)=>void
  const promise=new Promise<T>(done=>{resolve=done})
  return {promise,resolve}
}
beforeEach(()=>vi.clearAllMocks())
afterEach(cleanup)

test('the real-workspace adapter passes the unchanged saved recipe and plot context; demo never reads private data',async()=>{
  calls.readSurface.mockResolvedValue(surface('personal plot'))
  calls.readNavigation.mockResolvedValue(navigation('personal'))
  const onReturn=vi.fn()
  const view=render(<WorkspaceFlight planet={planet} startDirection={startDirection} onReturn={onReturn}/>)
  await screen.findByTestId('flight-contract-only')
  expect(calls.readSurface).not.toHaveBeenCalled()
  expect(calls.readNavigation).not.toHaveBeenCalled()
  expect(calls.scene.mock.lastCall?.[0]).toMatchObject({planet,workspacePath:undefined,token:undefined})
  view.rerender(<WorkspaceFlight planet={planet} startDirection={startDirection} onReturn={onReturn} workspacePath="synthetic-personal" token="test-session" initialPlotId="plot:personal plot"/>)
  await waitFor(()=>expect(screen.getByTestId('flight-contract-only').textContent).toBe('personal plot · personal'))
  expect(calls.scene.mock.lastCall?.[0]).toMatchObject({planet,workspacePath:'synthetic-personal',token:'test-session',initialPlotId:'plot:personal plot'})
})

test('changing workspace identity hides old data synchronously and discards late A replies even with the same body ID',async()=>{
  const pendingA=deferred<NavigationSnapshot>(),pendingB=deferred<SurfaceView>()
  calls.readSurface.mockImplementation(({path})=>path==='A'?Promise.resolve(surface('old private plot')):pendingB.promise)
  calls.readNavigation.mockImplementation((path)=>path==='A'?pendingA.promise:Promise.resolve(navigation('B')))
  const props={planet,startDirection,onReturn:vi.fn()}
  const view=render(<WorkspaceFlight {...props} workspacePath="A" token="old-session"/>)
  await waitFor(()=>expect(screen.getByTestId('flight-contract-only').textContent).toContain('old private plot'))
  view.rerender(<WorkspaceFlight {...props} workspacePath="B" token="new-session"/>)
  expect(screen.getByTestId('flight-contract-only').textContent).not.toContain('old private plot')
  await act(async()=>pendingA.resolve(navigation('old private navigation')))
  expect(screen.getByTestId('flight-contract-only').textContent).not.toContain('old private navigation')
  await act(async()=>pendingB.resolve(surface('new scoped plot')))
  await waitFor(()=>expect(screen.getByTestId('flight-contract-only').textContent).toBe('new scoped plot · B'))
  expect(calls.readNavigation.mock.calls.filter(([path])=>path==='A').every(([,signal])=>signal.aborted)).toBe(true)
})
