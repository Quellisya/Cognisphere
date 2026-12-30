import {expect,test} from 'vitest'
import {boundMaintenanceEdges} from './V2RD2CandidateOverlay'
import {projectFormalRoutes,projectCandidateRoutes} from './V2ROrbitRouteModel'
import {authorizeTransition,type NavigationSnapshot} from './V2RNavigationClient'
import type {KnowledgePlot,SurfaceLink} from './V2RSurfaceClient'
import type {SceneBody} from './V2RSceneModel'
import type {D2Suggestion} from './D2MaintenanceClient'
const plot=(id:string,noteId:string,planetId:string):KnowledgePlot=>({id:'plot:'+id,knowledgeId:id,noteId,sourceNoteId:noteId,noteIds:[noteId],planetId,regionId:'r',cityId:'c',districtId:'d',x:40,z:-100,name:id,status:'pending',stage:0,sourceMissing:false,recipe:{version:1,artRevision:2,seed:20,archetype:'arcade',style:'jade'}})
const a=plot('k1','note-1','p1'),b=plot('k2','note-2','p2')
const galaxy=(id:string,x:number):SceneBody=>({id,name:id,parent:'',kind:'\u661f\u7cfb',x,y:40,color:'#99bbcc'})
const g1=galaxy('g1',25),g2=galaxy('g2',75)
const planet=(id:string,parent:string):SceneBody=>({...galaxy(id,50),parent,kind:'\u5929\u4f53',celestial:'\u884c\u661f'})
const p1=planet('p1','g1'),p2=planet('p2','g2')
const snapshot:NavigationSnapshot={workspaceId:'w',revision:1,planets:[p1,p2],plots:[a,b],links:[],references:[],routes:[]}
const suggestion:D2Suggestion={id:'real-d2-id',revision:3,kind:'cross-domain-reference',status:'pending',claim:'fixture',conditions:'fixture',endpoints:[{knowledgeId:a.knowledgeId,noteId:a.noteId,title:'a',planetIds:['p1']},{knowledgeId:b.knowledgeId,noteId:b.noteId,title:'b',planetIds:['p2']}],evidence:[],canPreview:true,blocking:[]}
test('the same D2 identity projects read-only between actual endpoints without formal routes or flight authority',()=>{
 const original=JSON.stringify(snapshot),edges=boundMaintenanceEdges([suggestion],snapshot)
 expect(edges).toMatchObject([{id:'d2:'+suggestion.id,node:'k1',target:'k2',status:'candidate'}])
 expect(projectFormalRoutes(edges,snapshot.plots,[g1,g2,p1,p2],'').edges).toHaveLength(0)
 expect(projectCandidateRoutes(edges,snapshot.plots,[g1,g2,p1,p2],'').edges[0]).toMatchObject({id:'d2:'+suggestion.id,node:'g1',target:'g2',status:'candidate'})
 expect(authorizeTransition({...snapshot,links:edges as SurfaceLink[]},{planetId:'p1',selectedPlotId:a.id},{kind:'relation',targetPlanetId:'p2',targetPlotId:b.id,routeId:edges[0].id})).toBeUndefined()
 expect(JSON.stringify(snapshot)).toBe(original)
})
test('ignored/expired or missing endpoints never render candidate coordinates',()=>{
 for(const status of ['ignored','snoozed','expired','reviewed'] as const)expect(boundMaintenanceEdges([{...suggestion,status}],snapshot)).toEqual([])
 expect(boundMaintenanceEdges([{...suggestion,endpoints:[suggestion.endpoints[0],{...suggestion.endpoints[1],knowledgeId:undefined}]}],snapshot)).toEqual([])
 expect(boundMaintenanceEdges([suggestion],{...snapshot,plots:[a,{...b,sourceMissing:true}]})).toEqual([])
 expect(boundMaintenanceEdges([suggestion],{...snapshot,plots:[a]})).toEqual([])
})
