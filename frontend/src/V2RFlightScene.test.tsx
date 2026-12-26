import {afterEach, expect, test, vi} from 'vitest'
import {cleanup, fireEvent, render, screen, within,waitFor} from '@testing-library/react'
import {createFlightState, flightPose, stepFlight} from './V2RFlightModel'
import {makeFlightTerrain,terrainHydrologyStations} from './V2RFlightTerrain'
import {plotNormal} from './V2RKnowledgeLandscape'
import * as T from 'three'
import type {NavigationSnapshot} from './V2RNavigationClient'
import {V2RFlightScene, flightInput, flightKey, cloudVisualDensity, oneHopPlots, refreshLandscapeAtPose, learningGeometryRows, learningStepAvailable, type FlightNavigationFrame} from './V2RFlightScene'

// CPU-only failure-path test. No successful renderer or native frame is faked.
vi.mock('three', async importOriginal => {
  const actual = await importOriginal<typeof import('three')>()
  return {...actual, WebGLRenderer:class {constructor(){throw Error('No WebGL2 in CPU test')}}}
})
afterEach(cleanup)

test('WASD, Q/E and arrows map to independent aircraft controls',()=>{
  expect(['W','S','A','D','Q','E','ArrowRight','ArrowLeft','ArrowUp','ArrowDown'].map(flightKey)).toEqual([
    'forward','back','left','right','down','up','yawRight','yawLeft','pitchUp','pitchDown',
  ])
  expect(flightKey('constructor')).toBeUndefined()
  expect(flightKey('Escape')).toBeUndefined()
  expect(flightInput(new Set(['forward','back','left','up','pitchUp']),{x:0,y:0},.02)).toEqual({
    forward:0,strafe:-1,lift:1,yaw:0,pitch:1,
  })
})

test('bounded pointer drag applies finite independent yaw/pitch over successive real intervals',()=>{
  const held=new Set<'right'|'down'>(['right','down'])
  const drag={x:.035,y:-.015}
  expect(flightInput(held,drag,.02)).toEqual({forward:0,strafe:1,lift:-1,yaw:1,pitch:-.75})
  expect(drag.x).toBeCloseTo(.015)
  expect(drag.y).toBe(0)
  expect(flightInput(held,drag,.02).yaw).toBeCloseTo(.75)
  expect(drag.x).toBe(0)
  expect(flightInput(held,drag,0).yaw).toBe(0)
})

test('control mapping changes actual model heading, position and altitude, rather than a fixed itinerary',()=>{
  const start=createFlightState('local-personal-planet',{normal:[0,1,0]})
  const height=()=>10
  const toEast=flightInput(new Set(['forward','right','down']),{x:0,y:0},.05)
  const toWest=flightInput(new Set(['forward','left','down']),{x:0,y:0},.05)
  const a=stepFlight(start,toEast,.05,height), b=stepFlight(start,toWest,.05,height)
  expect(a.altitude).toBeLessThan(start.altitude)
  expect(a.normal).not.toEqual(b.normal)
  const turn=flightInput(new Set(['yawRight']),{x:0,y:0},.05)
  expect(stepFlight(a,turn,.05,height).heading).not.toEqual(a.heading)
  expect(a.planetId).toBe(start.planetId)
})

test('failed real WebGL setup exposes clear fallback and return without fabricating motion',()=>{
  const onReturn=vi.fn()
  const {container}=render(<V2RFlightScene planet={{
    id:'local-id',kind:'天体',celestial:'行星',name:'真实星球',parent:'galaxy',x:20,y:30,color:'#88ccff'
  }} onReturn={onReturn}/>)
  const flight=container.querySelector('[data-v2r-flight-scene]')!
  expect(flight.getAttribute('data-renderer')).toBe('unavailable')
  expect(flight.getAttribute('data-world-id')).toBe('local-id')
  expect(screen.getByRole('alert')).toBeTruthy()
  expect(container.querySelector('[data-flight-canvas]')?.hasAttribute('data-flight-pose')).toBe(false)
  expect((screen.getByRole('button',{name:'前进'}) as HTMLButtonElement).disabled).toBe(true)
  fireEvent.click(screen.getByRole('button',{name:'返回轨道视角'}))
  fireEvent.keyDown(container.querySelector('[data-flight-canvas]')!,{key:'Escape'})
  expect(onReturn).toHaveBeenCalledTimes(2)
})

test('fog remains clear outside actual cloud geometry, independent of altitude',()=>{
  expect(cloudVisualDensity({inside:false,density:.95})).toBe(0)
  expect(cloudVisualDensity({inside:true,density:.5})).toBe(.5)
  expect(cloudVisualDensity({inside:true,density:2})).toBe(1)
  expect(cloudVisualDensity({inside:true,density:NaN})).toBe(0)
})
test('one-hop overlay contains only actual local formal links; no projections, pending or cross-world duplication',()=>{
  const base={planetId:'local',regionId:'r',cityId:'c',districtId:'d',x:0,z:0,status:'pending' as const,stage:0,
    recipe:{version:1,artRevision:2,seed:5,archetype:'arcade',style:'jade'}}
  const rows=[
    {...base,id:'a',knowledgeId:'ka',name:'A'},
    {...base,id:'b',knowledgeId:'kb',name:'B'},
    {...base,id:'c',knowledgeId:'kc',name:'C'},
    {...base,id:'d',knowledgeId:'kd',name:'D',planetId:'elsewhere'},
  ]
  expect(oneHopPlots('a',rows,[
    {id:'real',node:'ka',target:'kb',kind:'应用'},
    {id:'duplicate',node:'kb',target:'ka',kind:'依赖'},
    {id:'pending',node:'ka',target:'kc',kind:'应用',status:'待复核'},
    {id:'projection',node:'ka',target:'kc',kind:'投影'},
    {id:'cross',node:'ka',target:'kd',kind:'应用'}
  ]).map(p=>p.id)).toEqual(['b'])
})

test('authoritative appearance refresh rebuilds the real selectable mesh at the same physical flight pose',()=>{
  const pose=createFlightState('local',{normal:[0,1,0],altitude:85,heading:[1,0,0]})
  const prior=JSON.stringify(flightPose(pose))
  const row={id:'plot:k',knowledgeId:'k',planetId:'local',regionId:'r',cityId:'c',districtId:'d',
    name:'缓存',x:0,z:-80,status:'unlocked' as const,stage:1,scale:1,
    recipe:{version:1,artRevision:2,seed:21,archetype:'arcade',style:'jade'}}
  function capture(record:typeof row){
    const world=refreshLandscapeAtPose([record],pose,()=>12)
    try{
      const target=world.coordinates(record.id)!
      const center=new T.Vector3(...target.position),normal=new T.Vector3(...target.normal)
      const hit=world.pick(new T.Raycaster(center.clone().addScaledVector(normal,50),normal.clone().negate()))!
      return {target,hit}
    }finally{world.dispose()}
  }
  const before=capture(row),after=capture({...row,scale:1.2,recipe:{...row.recipe,style:'copper'}})
  expect(JSON.stringify(flightPose(pose))).toBe(prior)
  expect(after.target).toEqual(before.target)
  expect(before.hit.plotId).toBe(after.hit.plotId)
  expect(before.hit.knowledgeId).toBe(after.hit.knowledgeId)
  expect(before.hit.geometryWorldScale?.[0]).toBeCloseTo(1)
  expect(after.hit.geometryWorldScale?.[0]).toBeCloseTo(1.2)
  expect(after.hit.geometryPalette).not.toEqual(before.hit.geometryPalette)
})

test('cross-world frame keeps selected id through transient empty fetch, restores authentic view and layers',async()=>{
  const planet={id:'origin',kind:'天体' as const,celestial:'行星' as const,name:'原星球',parent:'g',x:20,y:20,color:'#88ccff'}
  const pose=createFlightState(planet.id,{normal:[0,1,0],altitude:68})
  const frame:FlightNavigationFrame={planetId:planet.id,pose,selectedPlotId:'plot:ka',selectionSource:'ray',
    localHistory:[],regionFilter:'r',cityFilter:'c',districtFilter:'d',query:'源',page:0,paused:true,
    layers:{relations:false,jump:true,learning:false},activeView:'list',learningRouteId:'route-real'}
  const row={id:'plot:ka',knowledgeId:'ka',noteId:'note-a',sourceNoteId:'note-a',noteIds:['note-a'],
    planetId:planet.id,regionId:'r',cityId:'c',districtId:'d',x:0,z:-80,name:'源知识',
    recipe:{version:1 as const,artRevision:2 as const,seed:1,archetype:'arcade' as const,style:'jade' as const},status:'pending' as const,stage:0 as const,sourceMissing:false}
  const target={...row,id:'plot:kb',knowledgeId:'kb',noteId:'note-b',sourceNoteId:'note-b',noteIds:['note-b'],planetId:'destination',name:'目标知识'}
  const navigation:NavigationSnapshot={workspaceId:'personal-scope',revision:'real-revision',
    planets:[planet,{...planet,id:'destination',name:'目的星球'}],plots:[row,target],
    links:[{id:'persisted-edge',node:'ka',target:'kb',kind:'依赖'},{id:'incoming-edge',node:'kb',target:'ka',kind:'应用'}],
    references:[{name:'共同原文',noteId:'note-a',missing:false,ownerKnowledgeId:'ka',plotIds:[row.id,target.id]}],
    routes:[{id:'route-real',scope:'实际计划',deadline:'2026-12-26',scheduled:true,steps:[
      {number:1,nodeId:'ka',knowledgeId:'ka',plotId:row.id,planetId:planet.id,name:'源知识',done:false,skipped:'',missing:false},
      {number:2,nodeId:'kb',knowledgeId:'kb',plotId:target.id,planetId:target.planetId,name:'目标知识',done:false,skipped:'',missing:false},
    ]}]}
  vi.stubGlobal('fetch',vi.fn(async()=>Response.json({resolvedId:'note-a',note:{id:'note-a',source:'原始资料',body:'# 同一原文',expected_version:'v1'},references:[],attachments:[],versions:[],strict:true,agentReadable:false,shareEligible:false,galaxyIds:[],planetIds:[]})))
  const navigate=vi.fn(),back=vi.fn()
  const p={planet,onReturn:vi.fn(),workspacePath:'C:\\personal',restoreNavigation:frame,onNavigate:navigate,onBackNavigation:back,hasNavigationBack:true}
  const widget=render(<V2RFlightScene {...p}/>)
  expect(widget.container.querySelector('[data-v2r-flight-scene]')?.getAttribute('data-selected-plot-id')).toBe(row.id)
  widget.rerender(<V2RFlightScene {...p} plots={[row]} plotRevision="real-revision" navigation={navigation}/>)
  expect(widget.container.querySelector('[data-v2r-nav-view]')?.getAttribute('data-v2r-nav-view')).toBe('list')
  expect((screen.getByRole('checkbox',{name:'正式关系'}) as HTMLInputElement).checked).toBe(false)
  expect((screen.getByRole('checkbox',{name:'临时跃迁'}) as HTMLInputElement).checked).toBe(true)
  expect((screen.getByRole('combobox',{name:'学习计划'}) as HTMLSelectElement).value).toBe('route-real')
  const directed=screen.getByRole('button',{name:'沿正式关系前往 · 目标知识'})
  expect(directed.getAttribute('data-route-id')).toBe('persisted-edge')
  expect(widget.container.querySelector('button[data-route-id="incoming-edge"]')).toBeNull()
  expect(screen.getByRole('button',{name:'阅读引用 · 共同原文'}).getAttribute('data-reference-note-id')).toBe('note-a')
  fireEvent.click(screen.getByRole('button',{name:'返回上一星球'}))
  expect(back).toHaveBeenCalledOnce()
  expect(navigate).not.toHaveBeenCalled()
  vi.unstubAllGlobals()
})

test('filtered learning stages retain persisted 3 and 5 ordinals; skipped predecessor does not disable current stage',()=>{
  const third={number:3,nodeId:'real-k3',knowledgeId:'real-k3',plotId:'plot:real-k3',planetId:'planet-a',
    name:'第三阶段',done:false,skipped:'prior-knowledge-id',missing:false}
  const fifth={...third,number:5,nodeId:'real-k5',knowledgeId:null,plotId:null,planetId:'planet-b',
    name:'第五阶段',skipped:'',missing:false}
  expect(learningStepAvailable(third)).toBe(true)
  expect(learningStepAvailable(fifth)).toBe(true)
  expect(learningStepAvailable({...third,missing:true})).toBe(false)
  expect(learningStepAvailable({...third,done:true})).toBe(false)
  expect(learningGeometryRows([third,fifth])).toEqual([
    {id:'real-k3',number:3},{id:'planet:planet-b',number:5}
  ])
  expect(learningGeometryRows([third,{...fifth,missing:true}])).toEqual([
    {id:'real-k3',number:3},{id:'__missing_step_5',number:5}
  ])
})


test('C2 actual focused flight reader uses scoped library original and explicit stable reference, retaining selection and authority without a native GPU',async()=>{
 const planet={id:'planet-c2',kind:'天体' as const,celestial:'行星' as const,name:'原星球',parent:'g',x:20,y:20,color:'#88ccff'}
 const pose=createFlightState(planet.id,{normal:[0,1,0],altitude:68}),row={id:'plot:main',knowledgeId:'main',noteId:'note-a',sourceNoteId:'note-a',noteIds:['note-a','note-c'],planetId:planet.id,regionId:'r',cityId:'c',districtId:'d',x:0,z:-80,name:'实际地块',recipe:{version:1 as const,artRevision:2 as const,seed:1,archetype:'arcade' as const,style:'jade' as const},status:'pending' as const,stage:0 as const,sourceMissing:false}
 const frame:FlightNavigationFrame={planetId:planet.id,pose,selectedPlotId:row.id,selectionSource:'ray',localHistory:[],regionFilter:'',cityFilter:'',districtFilter:'',query:'',page:0,paused:false,layers:{relations:true,jump:false,learning:false},activeView:'reader'}
 const navigation:NavigationSnapshot={workspaceId:'workspace-stable',revision:'v1',planets:[planet],plots:[row],links:[],references:[{noteId:'note-a',name:'原始资料',source:'可信来源-A',missing:false,ownerKnowledgeId:'main',plotIds:[row.id]},{noteId:'note-c',name:'原始资料',source:'可信来源-C',missing:false,ownerKnowledgeId:null,plotIds:[row.id]}],routes:[]}
 const originals={'note-a':'# 真实原文\n原始公式 $x^2$，[关联原文](note:note-b)','note-b':'# 关联原文\n只读引用','note-c':'# 原始资料\n来自另一个可信来源 C'}
 const seen:{id:string;plotId:string|null}[]=[]
 vi.stubGlobal('fetch',vi.fn(async(address:string)=>{const url=new URL(address,'http://localhost'),id=url.pathname.split('/').at(-1)! as keyof typeof originals
   expect(url.searchParams.get('path')).toBe('fixture-scope');seen.push({id,plotId:url.searchParams.get('plotId')})
   if(!originals[id])return new Response(null,{status:404})
   return Response.json({resolvedId:id,note:{id,body:originals[id],source:id==='note-a'?'可信来源-A':id==='note-c'?'可信来源-C':'本地原始资料',expected_version:'v1'},references:id==='note-a'||id==='note-c'?[{plotId:row.id,knowledgeId:row.knowledgeId,planetId:planet.id,name:row.name,primary:id==='note-a'}]:[],attachments:id==='note-a'?[{id:'file-original',source:'figure.png',size:32,digest:'file-digest',mediaType:'image/png'}]:[],versions:[],strict:true,agentReadable:false,shareEligible:false,galaxyIds:[],planetIds:[planet.id]})
 }))
 const widget=render(<V2RFlightScene planet={planet} workspacePath="fixture-scope" token="test" plots={[row]} plotRevision="v1" navigation={navigation} restoreNavigation={frame} onReturn={()=>{}}/>)
 const aButton=widget.container.querySelector<HTMLButtonElement>('[data-reference-note-id="note-a"]')!,cButton=widget.container.querySelector<HTMLButtonElement>('[data-reference-note-id="note-c"]')!
 expect(aButton.querySelector('[data-reference-source]')?.textContent).toContain('可信来源-A');expect(cButton.querySelector('[data-reference-source]')?.textContent).toContain('可信来源-C')
 expect(aButton.getAttribute('aria-label')).not.toBe(cButton.getAttribute('aria-label'))
 expect(aButton.querySelector('[data-reference-owner]')?.getAttribute('data-reference-owner')).toContain(row.name)
 expect(cButton.querySelector('[data-reference-owner]')?.getAttribute('data-reference-owner')).toBe('暂无主归属')
 const reader=widget.container.querySelector<HTMLElement>('[data-v2r-flight-reader]')!
 await within(reader).findByRole('button',{name:'查看原文'})
 expect(reader.getAttribute('data-note-id')).toBe('note-a');expect(reader.getAttribute('data-reader-plot-context')).toBe(row.id)
 expect(reader.querySelector('[data-library-state=ready] [data-strict=true]')).toBeTruthy()
 fireEvent.click(within(reader).getByRole('button',{name:'查看原文'}));expect(reader.querySelector('[data-note-markdown-original]')?.textContent).toBe(originals['note-a'])
 fireEvent.click(within(reader).getByRole('button',{name:'返回阅读'}));const link=reader.querySelector<HTMLElement>('[data-reader-reference="note-b"]')!;fireEvent.click(link)
 await waitFor(()=>expect(reader.getAttribute('data-note-id')).toBe('note-b'));expect(reader.getAttribute('data-reader-plot-context')).toBeNull()
 fireEvent.click(within(reader).getByRole('button',{name:'返回上一笔记'}));await waitFor(()=>expect(reader.getAttribute('data-note-id')).toBe('note-a'))
 expect(seen).toContainEqual({id:'note-a',plotId:row.id});expect(seen).toContainEqual({id:'note-b',plotId:null})
 expect(widget.container.querySelector('[data-v2r-flight-scene]')?.getAttribute('data-selected-plot-id')).toBe(row.id)
 fireEvent.click(cButton);await waitFor(()=>expect(reader.getAttribute('data-note-id')).toBe('note-c'));expect(seen).toContainEqual({id:'note-c',plotId:row.id});expect(reader.textContent).toContain('来自另一个可信来源 C')
 fireEvent.click(within(reader).getByRole('button',{name:'返回建筑详情'}));expect(widget.container.querySelector('[data-v2r-flight-reader]')).toBeNull()
 expect(widget.container.querySelector('[data-v2r-flight-scene]')?.getAttribute('data-selected-plot-id')).toBe(row.id)
 vi.unstubAllGlobals()
})


test('public town is offered only after a successful empty typed surface read, never for a legacy body or an unread workspace',()=>{
  const basis={id:'p',kind:'\u5929\u4f53' as const,celestial:'\u884c\u661f' as const,name:'typed',parent:'galaxy',x:0,y:0,color:'#fff'}
  const planet={...basis,environmentRecipe:{version:1 as const,visualType:'temperate-coast' as const,seed:87}}
  const props={onReturn:vi.fn(),workspacePath:'C:\\synthetic',token:'unused',hydrologyProtection:[],hydrologyProtectionRevision:'a'.repeat(64)}
  const view=render(<V2RFlightScene {...props} planet={planet}/>)
  expect(view.container.querySelector('[data-flight-public-overview]')).toBeNull()
  view.rerender(<V2RFlightScene {...props} planet={planet} plots={[]} plotRevision={0}/>)
  // No CPU test claims a successful WebGL frame. The authoritative-empty
  // offer appears, but the unavailable renderer makes the action disabled.
  expect((view.container.querySelector('[data-flight-public-overview]') as HTMLButtonElement).disabled).toBe(true)
  view.rerender(<V2RFlightScene {...props} planet={basis} plots={[]} plotRevision={0}/>)
  expect(view.container.querySelector('[data-flight-public-overview]')).toBeNull()
})


test('natural scenery stays folded and its options equal the actual seeded station coordinates, never guesses from a title',()=>{
 const basis={id:'planet-1',kind:'\u5929\u4f53' as const,celestial:'\u884c\u661f' as const,name:'unrelated name',parent:'g',x:0,y:0,color:'#fff'}
 const recipe={version:1 as const,visualType:'temperate-coast' as const,seed:87}
 const props={onReturn:vi.fn(),workspacePath:'C:\\synthetic',token:'unused',plotRevision:0,plots:[]}
 const view=render(<V2RFlightScene {...props} planet={{...basis,environmentRecipe:recipe}}/>)
 expect(view.container.querySelector('[data-v2r-hydrology]')).toBeNull() // direct unprotected personal entry is rejected
 const protection=[{x:470,z:80}]
 view.rerender(<V2RFlightScene {...props} planet={{...basis,environmentRecipe:recipe}} hydrologyProtection={protection} hydrologyProtectionRevision={'b'.repeat(64)}/>)
 const details=view.container.querySelector<HTMLDetailsElement>('[data-v2r-hydrology]')!
 expect(details).toBeTruthy();expect(details.open).toBe(false)
 const options=Array.from(details.querySelectorAll<HTMLOptionElement>('option[data-hydrology-station]'))
 const expected=terrainHydrologyStations(basis.id,recipe,protection)
 expect(expected).toHaveLength(3)
 expect(options.map(o=>[o.value,Number(o.dataset.chartX),Number(o.dataset.chartZ),o.dataset.hydrologyId,Number(o.dataset.waterSurface),Number(o.dataset.waterDepth)])).toEqual(expected.map(q=>[q.id,q.x,q.z,q.hydrologyId,q.waterSurface,q.waterDepth]))
 expect((details.querySelector('[data-flight-scenery-locate]') as HTMLButtonElement).disabled).toBe(true)
 expect(details.querySelector('option[value="waterfront"]')).toBeNull() // no GPU/real layout receipt
 view.rerender(<V2RFlightScene {...props} planet={basis}/>)
 expect(view.container.querySelector('[data-v2r-hydrology]')).toBeNull()
})

test('the scene landscape factory passes the same real water surface and banks to an empty typed world waterfront, without knowledge targets',()=>{
 const recipe={version:1 as const,visualType:'temperate-coast' as const,seed:87},planetId='planet-1'
 const terrain=makeFlightTerrain(planetId,recipe)
 const pose=createFlightState(planetId,{normal:[0,1,0],altitude:280})
 const landscape=refreshLandscapeAtPose([],pose,n=>terrain.collisionHeight(n),recipe,n=>!terrain.sampler(n).water,terrain.meshGroundHeight,n=>terrain.sampler(n))
 try{
  const b=landscape.waterfrontBounds();if(!b)throw Error('actual waterfront plan is missing')
  const wet=terrain.sampler(plotNormal(b.x,b.z)),west=terrain.sampler(plotNormal(...b.west)),east=terrain.sampler(plotNormal(...b.east))
  expect(wet.water&&wet.waterDepth>0).toBe(true);expect(wet.hydrologyId).toBe(b.waterId)
  expect(west.water).toBe(false);expect(east.water).toBe(false);expect(b.span).toBeGreaterThan(0)
  expect(landscape.targets()).toEqual([])
  const group=landscape.root.getObjectByName('public-waterfront:temperate-coast')
  expect(group).toBeTruthy();expect(group?.userData.decorativeOnly).toBe(true)
  expect(group?.children.some(c=>c instanceof T.InstancedMesh)).toBe(true)
 }finally{landscape.dispose();terrain.dispose()}
})


test('one historical footprint is the same actual dry protected ground in terrain, water survey and anonymous public layout',()=>{
 const recipe={version:1 as const,visualType:'temperate-coast' as const,seed:87},planetId='planet-1',protection=[{x:470,z:80}]
 const terrain=makeFlightTerrain(planetId,recipe,protection)
 const pose=createFlightState(planetId,{normal:[0,1,0],altitude:280})
 const world=refreshLandscapeAtPose([],pose,n=>terrain.collisionHeight(n),recipe,n=>!terrain.sampler(n).water,terrain.meshGroundHeight,n=>terrain.sampler(n),protection)
 try{
  for(const dx of [-12,0,12])for(const dz of [-12,0,12]){
   const p=plotNormal(470+dx,80+dz),q=terrain.sampler(p)
   expect(q.water).toBe(false);expect(q.groundHeight).toBeGreaterThanOrEqual(q.height)
  }
  expect(terrain.hydrologyProtectionStatus.status).toBe('witnessed')
  expect(world.targets()).toEqual([])
  const bridge=world.waterfrontBounds()
  if(bridge){
   expect(terrain.sampler(plotNormal(...bridge.west)).water).toBe(false)
   expect(terrain.sampler(plotNormal(...bridge.east)).water).toBe(false)
   expect(Math.abs(bridge.z-80)>12||Math.abs(bridge.x-470)>12).toBe(true)
  }
 }finally{world.dispose();terrain.dispose()}
})
