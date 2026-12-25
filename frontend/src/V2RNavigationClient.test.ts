import {expect,test} from 'vitest'
import {authorizeTransition,type NavigationSnapshot} from './V2RNavigationClient'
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
