import {createScaleFixtureRegistry} from './scale-data.mjs';
let registry=null;
const plans=new Map();
self.addEventListener('message',e=>{
 const m=e.data;
 try{
  if(m==='build'){
   const src=createScaleFixtureRegistry();registry=src.registry;
   const {registry:_,...fixture}=src;self.postMessage({fixture});return;
  }
  if(!registry||!m||!Number.isSafeInteger(m.seq))throw Error('隔离配方工作线程未准备');
  if(m.kind==='recipe-preview'){
   plans.clear();const plan=registry.previewRecipe(m.knowledgeId,{style:m.style,artRevision:m.artRevision});
   const id='preview:'+m.seq;plans.set(id,plan);
   self.postMessage({seq:m.seq,receipt:{token:id,knowledgeId:plan.knowledgeId,from:plan.from,to:plan.to}});return;
  }
  if(m.kind==='recipe-cancel'){plans.delete(m.token);self.postMessage({seq:m.seq,receipt:{cancelled:true}});return;}
  if(m.kind==='recipe-commit'){
   const plan=plans.get(m.token);plans.delete(m.token);
   if(!plan||m.approved!==true)throw Error('变体预览或确认缺失');
   const receipt=registry.commitRecipe(plan,{approved:true,idempotencyKey:'scale-ui-recipe:'+m.seq});
   self.postMessage({seq:m.seq,receipt:{row:registry.get(plan.knowledgeId),contractReceipt:receipt}});return;
  }
  throw Error('隔离配方操作不存在');
 }catch(error){self.postMessage({...(Number.isSafeInteger(m?.seq)?{seq:m.seq}:{}),error:String(error?.message??error)});}
});