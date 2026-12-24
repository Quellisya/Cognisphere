import {mountLearning} from './learning.mjs';
import {createLearningFixture} from './fixture.mjs';
import {fixtureRegistry} from '../contract/registry.mjs';

const q=id=>document.getElementById(id),events=[];
let camera=[4,3,11],graphHistory=['universe','G0S:planet-1'],paused=false,reject=false;
q('turn').onclick=()=>{camera=camera.map(x=>x+2);q('pose').value=camera.join(',');};
const prepStart=performance.now(),reg=fixtureRegistry(10000),fixture=createLearningFixture({mappedRecords:reg.list(),count:100000});
const fixturePreparationMs=performance.now()-prepStart;
const api=mountLearning({host:q('learning-host'),...fixture,getActivePlanet:()=>'G0S:planet-1',
 onOpen(){const receipt={camera:[...camera],history:[...graphHistory]};paused=true;events.push({type:'open',receipt,indexAtOpen:api.describe().index});return receipt;},
 onClose(receipt,meta){camera=receipt.camera;graphHistory=receipt.history;paused=false;q('pose').value=camera.join(',');events.push({type:'close',reason:meta.reason});},
 onInteraction(kind,phase,event,detail){events.push({type:"interaction",kind,phase,trusted:event?.isTrusted??false,...detail});},
 onLocate(row){events.push({type:'locate',knowledgeId:row.knowledgeId,planetId:row.planetId,buildingId:row.buildingId,plot:row.plot});
  if(reject){reject=false;return false;}
  camera=[row.plot.x,3,row.plot.z];graphHistory=[...graphHistory,row.knowledgeId];q('pose').value=camera.join(',');return true;}
});
q('search-entry').onclick=()=>api.open('search');q('today-entry').onclick=()=>api.open('today');q('index-entry').onclick=()=>api.open('index');
window.g0LearningHarness=Object.freeze({read:()=>({ui:api.describe(),fixturePreparationMs,paused,camera:[...camera],history:[...graphHistory],events:events.slice()}),
 poisonNextLocate:()=>{reject=true;}});
