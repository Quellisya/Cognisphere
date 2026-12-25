import {expect,test} from 'vitest'
import {boundCandidateEdges} from './C5CandidateOverlay'
import {projectFormalRoutes,projectCandidateRoutes} from './V2ROrbitRouteModel'
import {authorizeTransition,type NavigationSnapshot} from './V2RNavigationClient'
import type {KnowledgePlot,SurfaceLink} from './V2RSurfaceClient'
import type {C5Task,C5Item} from './C5Client'
import type {SceneBody} from './V2RSceneModel'
const plot=(id:string,noteId:string,planetId:string):KnowledgePlot=>({id:'plot:'+id,knowledgeId:id,noteId,sourceNoteId:noteId,noteIds:[noteId],planetId,regionId:'r',cityId:'c',districtId:'d',x:40,z:-100,name:id,status:'pending',stage:0,sourceMissing:false,recipe:{version:1,artRevision:2,seed:20,archetype:'arcade',style:'jade'}})
const a=plot('k1','note-1','p1'),b=plot('k2','note-2','p2')
const galaxy=(id:string,x:number):SceneBody=>({id,name:id,parent:'',kind:'星系',x,y:40,color:'#99bbcc'})
const g1=galaxy('g1',25),g2=galaxy('g2',75)
const planet=(id:string,parent:string):SceneBody=>({...galaxy(id,50),parent,kind:'天体',celestial:'行星'})
const p1=planet('p1','g1'),p2=planet('p2','g2')
const snapshot:NavigationSnapshot={workspaceId:'w',revision:1,planets:[p1,p2],plots:[a,b],links:[],references:[],routes:[]}
const item=(id:string,kind:C5Item['kind'],binding?:string):C5Item=>({id,kind,binding,title:id,reason:'candidate',dependsOn:[],branchId:'br',evidence:[],matches:[],status:'candidate'})
const aItem=item('concept-a','knowledge','note-1'),bItem=item('concept-b','knowledge','note-2')
const relation={...item('relation-one','relation'),sourceId:aItem.id,targetId:bItem.id}
const task:C5Task={id:'task',status:'ready',version:1,scopeId:'scope',skillId:'analysis',skillVersion:1,mode:'analogy',branches:[],items:[aItem,bItem,relation],missing:[]}
test('only real stable bound two endpoints project gray without creating a formal route or authorizing flight',()=>{
 const original=JSON.stringify(snapshot)
 const edges=boundCandidateEdges([task],snapshot);expect(edges).toHaveLength(1)
 expect(edges[0]).toMatchObject({node:'k1',target:'k2',id:'c5:task:relation-one',status:'candidate',candidateId:'relation-one'})
 const bodies=[g1,g2,p1,p2]
 expect(projectFormalRoutes(edges,snapshot.plots,bodies,'').edges).toHaveLength(0)
 const candidate=projectCandidateRoutes(edges,snapshot.plots,bodies,'')
 expect(candidate.edges).toHaveLength(1);expect(candidate.edges[0]).toMatchObject({node:'g1',target:'g2',status:'candidate',id:'c5:task:relation-one'})
 const forbidden={...snapshot,links:edges as SurfaceLink[]}
 expect(authorizeTransition(forbidden,{planetId:'p1',selectedPlotId:a.id},{kind:'relation',targetPlanetId:'p2',targetPlotId:b.id,routeId:edges[0].id})).toBeUndefined()
 expect(JSON.stringify(snapshot)).toBe(original)
})
test('missing/ambiguous bindings, revoked tasks, ignored and unplaced endpoints never invent coordinates',()=>{
 expect(boundCandidateEdges([{...task,items:[aItem,{...bItem,binding:null},relation]}],snapshot)).toEqual([])
 expect(boundCandidateEdges([{...task,status:'invalidated'}],snapshot)).toEqual([])
 expect(boundCandidateEdges([{...task,items:[aItem,bItem,{...relation,status:'ignored'}]}],snapshot)).toEqual([])
 expect(boundCandidateEdges([{...task,items:[aItem,{...bItem,status:'ambiguous'},relation]}],snapshot)).toEqual([])
 expect(boundCandidateEdges([task],{...snapshot,plots:[a,{...b,sourceMissing:true}]})).toEqual([])
 const duplicate=plot('other-k2','note-2','p2')
 expect(boundCandidateEdges([task],{...snapshot,plots:[a,b,duplicate]})).toEqual([])
 const owner={noteId:'note-2',name:'original',missing:false,ownerKnowledgeId:b.knowledgeId,plotIds:[b.id,duplicate.id]}
 expect(boundCandidateEdges([task],{...snapshot,plots:[a,b,duplicate],references:[owner]}).map(x=>x.target)).toEqual(['k2'])
})
