import {describe,it,expect} from 'vitest'
import * as T from 'three'
import {makeHistoricalMarkers,historicalTarget,type MigrationHistory} from './V2RMigrationScene'
import {plotCoordinate} from './V2RKnowledgeLandscape'
const base:MigrationHistory={id:'migration-event-1',changeId:'actual-change-1',at:'2026-12-26T00:00:00Z',reason:'explicit confirmed migration',
 knowledgeId:'k',plotId:'plot:k',noteId:'note-k',fromPlanetId:'old',from:{x:-60,z:-64},toPlanetId:'intermediate',to:{x:24,z:-88},
 current:{planetId:'current',x:48,z:-112},status:'available',sourceGone:false,sourceArchived:false}
describe('D4 actual historic addresses are not knowledge entities',()=>{
 it('uses old chart location, preserves identity, visits latest actual destination not intermediate migration or fake edge',()=>{
  const record=JSON.stringify(base),target=historicalTarget('old',base,()=>12)!
  expect(target.position).toEqual(plotCoordinate(-60,-64,()=>12).position)
  expect(target.destination).toEqual(base.current);expect(target.previousDestination.planetId).toBe('intermediate')
  expect(target).toMatchObject({historyId:base.id,knowledgeId:base.knowledgeId,plotId:base.plotId,noteId:base.noteId,formal:false,decorativeOnly:true})
  expect(historicalTarget('current',base,()=>12)).toBeUndefined()
  expect(historicalTarget('old',{...base,status:'target-archived'},()=>12)?.destination).toBeNull()
  expect(historicalTarget('old',{...base,sourceArchived:true},()=>12)).toBeUndefined()
  expect(JSON.stringify(base)).toBe(record)
 })
 it('multiple actual receipts share one visual port without collapsing stable navigation ids; picking is disabled',()=>{
  const a=makeHistoricalMarkers('old',[base,{...base,id:'migration-event-2'}, {...base,id:'malformed',from:{x:NaN,z:42}}],()=>12)
  const target=a.coordinates(base.id)!;expect(a.targets()).toHaveLength(2)
  const normal=new T.Vector3(...target.normal),cam=new T.Vector3(...target.position).addScaledVector(normal,30)
  a.update(cam,true);expect(a.root.children).toHaveLength(1)
  expect(a.root.children[0].userData.historyIds).toEqual(['migration-event-1','migration-event-2'])
  a.highlight('migration-event-2')
  const ray=new T.Raycaster(cam,normal.clone().negate())
  expect(ray.intersectObject(a.root,true)).toEqual([])
  expect(a.coordinates('migration-event-2')?.position).toEqual(target.position)
  a.update(new T.Vector3(0,82000,0),true);expect(a.root.children).toHaveLength(0)
  expect(a.coordinates('migration-event-1')).toEqual(target)
  a.dispose();expect(a.root.children).toHaveLength(0)
 })
 it('real records remain address-indexed outside rendering budget; no fabricated markers for empty legacy input',()=>{
  const rows=Array.from({length:120},(_,i)=>({...base,id:'port-'+i,from:{x:-60+i*5,z:-64}}))
  const a=makeHistoricalMarkers('old',rows,()=>0);expect(a.targets()).toHaveLength(120)
  a.update(new T.Vector3(0,36050,0),true);expect(a.root.children).toHaveLength(80)
  a.highlight('port-119');expect(a.root.children.some(g=>g.userData.historyIds.includes('port-119'))).toBe(true)
  a.dispose()
  const empty=makeHistoricalMarkers('old',[],()=>0);empty.update(new T.Vector3(0,36050,0),true);expect(empty.root.children).toHaveLength(0);empty.dispose()
 })
})
