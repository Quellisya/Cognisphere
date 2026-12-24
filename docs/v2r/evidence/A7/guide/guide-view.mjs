// Renderer-local state only. No browser/Node IO or business-service imports.
export const forms = Object.freeze(['solid','hologram','icon']);
const valid = v=>{if(!forms.includes(v))throw new RangeError('unknown guide appearance'); return v;};
export function createGuideView(binding, initial='solid'){
  // Binding is never altered/cloned: profile, conversation and draft remain owned by the caller.
  const {workspaceId,guideId,profileId}=binding;
  if(![workspaceId,guideId,profileId].every(s=>typeof s==='string'&&s.length))throw new Error('missing stable guide binding');
  const id=Object.freeze({workspaceId,guideId,profileId});
  let shown=valid(initial),desired=shown,t=1; const total=.38;
  const select=(name,{reducedMotion=false}={})=>{
    valid(name);
    if(reducedMotion){desired=shown=name;t=1;return;}
    if(name===desired)return;
    shown = t<.5 ? shown : desired; desired=name;t=name===shown?1:0;
  };
  const frame=(seconds=0)=>{
    if(!Number.isFinite(seconds)||seconds<0)throw new RangeError('dt must be nonnegative finite seconds');
    t=Math.min(1,t+seconds/total);if(t===1)shown=desired;
    const a=t<.5 ? 1-2*t : 2*t-1; const e=a*a*(3-2*a);
    // Use a scene-local pivot. Never rescale a selection/camera or business object.
    return Object.freeze({identity:id,form:t<.5?shown:desired,scale:.72+.28*e,lightIntensity:.24+.76*e,settled:t===1});
  };
  return Object.freeze({select,frame});
}