import assert from 'node:assert/strict';
import {createGuideView,forms} from './guide-view.mjs';
const source=Object.freeze({workspaceId:'isolated-a7',guideId:'guide.workspace',profileId:'same-profile',name:'保留原名',conversationId:'unchanged',draft:'未发送的草稿',permissions:Object.freeze({online:false}),knowledge:17,resources:9});
let snapshot=JSON.stringify(source);
for(const initial of forms){
  const c=createGuideView(source,initial),id=c.frame().identity;
  for(const next of forms){
    c.select(next); const a=c.frame(.04);assert.equal(a.identity,id);
    assert.equal(c.frame(1).form,next);
    c.select(initial,{reducedMotion:true}); assert.deepEqual(c.frame(),{identity:id,form:initial,scale:1,lightIntensity:1,settled:true});
  }
  c.select('hologram');c.frame(.07);c.select('icon');assert.equal(c.frame(1).form,'icon');
  c.select('icon');assert.equal(c.frame().settled,true);
  assert.throws(()=>c.select('new-character'));assert.throws(()=>c.frame(-1));
}
assert.equal(JSON.stringify(source),snapshot);
console.log('PASS: 9 pairwise changes and returns, stable identity object, interrupted transitions/reduced motion, frozen workspace inputs and draft untouched.');
