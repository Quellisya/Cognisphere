import {expect,test} from 'vitest'
import {authorizeTransition,resolveHistoricalDestination,type NavigationSnapshot} from './V2RNavigationClient'
import type {KnowledgePlot} from './V2RSurfaceClient'
const plot=(id:string,planetId:string):KnowledgePlot=>({id:'plot:'+id,knowledgeId:id,noteId:'note:'+id,sourceNoteId:'note:'+id,noteIds:['note:'+id],planetId,regionId:'r',cityId:'c',districtId:'d',x:40,z:-100,name:id,status:'pending',stage:0,sourceMissing:false,recipe:{version:1,artRevision:2,seed:20,archetype:'arcade',style:'jade'}})
const a=plot('a','p1'),b=plot('b','p2'),c=plot('c','p3')
const snapshot:NavigationSnapshot={workspaceId:'w',revision:'version',planets:['p1','p2','p3'].map((id,i)=>({id,name:id,parent:'g'+i,kind:'天体',celestial:'行星'})),plots:[a,b,c],links:[{id:'edge',node:a.knowledgeId,target:b.knowledgeId,kind:'依赖'}],references:[],routes:[{id:'plan',scope:'actual exam',deadline:'2027-01-01',scheduled:true,steps:[{number:3,nodeId:'b',knowledgeId:'b',plotId:b.id,planetId:'p2',name:'b',done:false,skipped:'',missing:false}]}]}
const source={planetId:'p1',selectedPlotId:a.id}
test('directed relation validation checks actual edge, origin and destination rather than guessing names',()=>{
 expect(authorizeTransition(snapshot,source,{kind:'relation',targetPlanetId:'p2',targetPlotId:b.id,routeId:'edge'})).toMatchObject({edgeId:'edge',sourcePlotId:a.id,targetPlotId:b.id})
 expect(authorizeTransition(snapshot,{planetId:'p2',selectedPlotId:b.id},{kind:'relation',targetPlanetId:'p1',targetPlotId:a.id,routeId:'edge'})).toBeUndefined()
 expect(authorizeTransition(snapshot,source,{kind:'relation',targetPlanetId:'p3',targetPlotId:c.id,routeId:'edge'})).toBeUndefined()
 expect(authorizeTransition(snapshot,source,{kind:'relation',targetPlanetId:'p2',targetPlotId:b.id,routeId:'unknown'})).toBeUndefined()
})
test('free jump requires actual endpoint but no edge; numbered learning visit must use real route step',()=>{
 expect(authorizeTransition(snapshot,source,{kind:'free',targetPlanetId:'p3',targetPlotId:c.id})).toMatchObject({kind:'free',targetPlanetId:'p3'})
 expect(authorizeTransition(snapshot,source,{kind:'free',targetPlanetId:'forged'})).toBeUndefined()
 expect(authorizeTransition(snapshot,source,{kind:'learning',targetPlanetId:'p2',targetPlotId:b.id,routeId:'plan'})).toMatchObject({routeId:'plan',routeNumber:3})
 expect(authorizeTransition(snapshot,source,{kind:'learning',targetPlanetId:'p3',targetPlotId:c.id,routeId:'plan'})).toBeUndefined()
 expect(snapshot.links).toHaveLength(1)
})


test('noncontiguous saved ordinals remain exact and a skipped predecessor does not disable a current step',()=>{
 const step={...snapshot.routes[0].steps[0],number:4,skipped:'previous-prerequisite'}
 const duplicate={...step,number:7,nodeId:'alias-of-b'}
 const view={...snapshot,routes:[{...snapshot.routes[0],steps:[step,duplicate]}]}
 const request={kind:'learning' as const,targetPlanetId:'p2',targetPlotId:b.id,routeId:'plan'}
 expect(authorizeTransition(view,source,request)).toBeUndefined()
 expect(authorizeTransition(view,source,{...request,routeNumber:4})).toMatchObject({routeNumber:4})
 expect(authorizeTransition(view,source,{...request,routeNumber:7})).toMatchObject({routeNumber:7})
 expect(authorizeTransition(view,source,{...request,routeNumber:1})).toBeUndefined()
 expect(authorizeTransition({...view,routes:[{...view.routes[0],steps:[{...step,done:true}]}]},source,{...request,routeNumber:4})).toBeUndefined()
})

test('D4 real migration receipt locates origin independently of moved knowledge, and current only through actual stable plot',()=>{
 const port={id:'actual-history',changeId:'actual-change',at:'2026-12-26',reason:'synthetic test',knowledgeId:b.knowledgeId,plotId:b.id,noteId:b.noteId!,
  fromPlanetId:'p1',from:{x:-99,z:30},toPlanetId:'p3',to:{x:20,z:40},current:{planetId:'p2',x:b.x,z:b.z},status:'available' as const,sourceGone:false,sourceArchived:false}
 const latest={...snapshot,migrationPorts:[port]}
 const origin=resolveHistoricalDestination(latest,port.id,'origin')!,current=resolveHistoricalDestination(latest,port.id,'current')!
 expect(origin).toEqual({kind:'history',historyId:port.id,historyTarget:'origin',targetPlanetId:'p1'})
 expect(current.targetPlanetId).toBe('p2');expect(current.targetPlotId).toBe(b.id)
 expect(authorizeTransition(latest,source,current)).toMatchObject({historyId:port.id,historyTarget:'current',targetPlotId:b.id})
 expect(authorizeTransition(latest,source,{...current,targetPlanetId:'p3'})).toBeUndefined()
 expect(resolveHistoricalDestination({...latest,migrationPorts:[{...port,sourceArchived:true}]},port.id,'origin')).toBeUndefined()
 expect(resolveHistoricalDestination({...latest,migrationPorts:[{...port,status:'target-missing',current:null}]},port.id,'current')).toBeUndefined()
 expect(resolveHistoricalDestination({...latest,plots:[a,{...b,x:b.x+1},c]},port.id,'current')).toBeUndefined()
 expect(authorizeTransition({...snapshot,links:[],pendingLinks:[{...snapshot.links[0],status:'pending'}]},source,{kind:'relation',targetPlanetId:'p2',targetPlotId:b.id,routeId:'edge'})).toBeUndefined()
})
