// Candidate art revision 2; A9 district-kit grammar of glazing/piers, copper frames,
// lamp rails, planted approach and rear vents, using shared palette.
export const ART_REVISION=2;
export const colors={darktile:[0x3d5153,.72,.20],bronze:[0xc8975b,.45,.5],tealpanel:[0x4c7775,.54,.28],sandstone:[0xbb9b75,.76,.07],cream:[0xe1c893,.8,.03],signal:[0x5ed8cf,.35,.18],darkwood:[0x755444,.70,.05]};
export function enrich(add,{a,w,d,h,front,deck,ceiling,coat,stage,near}){
 const xw=w/2,top=deck+h*.88;
 for(const sign of [-1,1]){
  const x=sign*(w*.25+.31),pane=w*.5-1.05;
  add('facade-spandrel','tealpanel',x,deck+.22,front+.035,pane,.40,.18);
  add('window-sill','sandstone',x,deck+.46,front+.135,pane+.08,.10,.28);
  add('window-lintel','metal',x,top+.04,front+.10,pane+.07,.18,.26);
  add('door-casing','metal',sign*.93,deck+1.32,front+.155,.32,2.64,.44);
  add('door-inlay','bronze',sign*.78,deck+1.32,front+.38,.055,2.64,.065);
  add('wall-pillar','ceramic',sign*(xw-.16),deck+h*.5,front-.11,.43,h,.52);
  add('pier-cap','bronze',sign*(xw-.16),top+.25,front-.11,.58,.16,.65);
  add('pier-plinth','darktile',sign*(xw-.16),deck+.20,front-.1,.58,.38,.68);
 }
 add('portal-hood',coat,0,deck+2.73,front+.37,2.4,.23,.81);
 add('portal-hood-face','bronze',0,deck+2.69,front+.79,2.41,.11,.09);
 add('portal-transom','recess',0,deck+2.47,front+.20,1.45,.34,.17);
 add('portal-transom-light','lamp',0,deck+2.47,front+.31,1.22,.065,.065);
 add('eave-underlight','lamp',0,ceiling-.23,front+.02,w*.84,.075,.11);
 for(const s of [-1,1]){
  add('side-sill','darktile',s*(xw+.05),deck+.18,0,.18,.34,d-.14);
  add('side-fascia',coat,s*(xw+.05),ceiling-.22,0,.18,.38,d+.12);
  for(const z of [-d*.22,d*.19]){
   add('side-recess','recess',s*(xw+.035),deck+h*.50,z,.14,h*.54,d*.26);
   add('side-inset','waterglass',s*(xw+.13),deck+h*.50,z,.08,h*.44,d*.21);
  }
 }
 add('rear-plinth','darktile',0,deck+.21,-front-.05,w,.40,.17);
 add('rear-service-door','metal',w*.25,deck+1.23,-front-.06,1.50,2.46,.17);
 add('rear-service-header','bronze',w*.25,deck+2.5,-front-.12,1.77,.15,.21);
 if(a==='arcade'){
  add('eave-trim',coat,0,ceiling+.07,front+.18,w+.42,.24,.35);
  add('ridge-cap','bronze',0,ceiling+.85,0,.19,.20,d+.51);
 }else if(a==='terrace'){
  add('upper-window','recess',w*.15,ceiling+.68,-.45+d*.34,w*.45,.64,.18);
  add('upper-window-inset','waterglass',w*.15,ceiling+.68,-.45+d*.37,w*.41,.46,.10);
  add('upper-cornice','bronze',w*.15,ceiling+1.25,-.45+d*.37,w*.59,.15,.17);
 }else{
  add('drum-band','bronze',0,ceiling+.92,0,w*.69,.18,d*.79,'drum');
  add('drum-plinth','metal',0,ceiling+.16,0,w*.7,.25,d*.80,'drum');
 }
 if(!near)return;
 for(const s of [-1,1]){
  add('door-grip','bronze',s*.68,deck+1.14,front+.42,.08,.34,.10);
  add('door-jamb-light','lamp',s*.98,deck+2.2,front+.39,.11,.27,.13);
  add('door-plaque','signal',s*1.16,deck+1.49,front+.31,.13,.21,.065);
  const x=s*1.28;
  add('rail-post','metal',x,.61,front+.66,.095,1,.11);
  add('rail-post','metal',x,.74,front+.19,.095,1.0,.11);
  add('handrail','bronze',x,1.10,front+.43,.13,.09,.55);
  add('stanchion','darktile',s*(xw-.72),.32,front+.53,.52,.32,.48);
  add('porch-lamp-housing','metal',s*(xw-.3),deck+2.21,front+.175,.35,.65,.26);
  add('porch-lamp-lens','lamp',s*(xw-.3),deck+2.21,front+.34,.22,.42,.055);
 }
 add('entry-mat','darktile',0,deck+.015,front-.34,1.58,.03,.82);
 // Furniture has legs/backs, plus actual warm and dark surfaces, seat, screen.
 add('desk-face','darkwood',-.8,deck+.43,.38,1.70,.65,.085);
 add('desk-kick','metal',-.8,deck+.08,.43,1.76,.14,.09);
 add('console-stand','metal',-.98,deck+.93,-.05,.20,.33,.23);
 add('console-bezel','recess',-.98,deck+1.2,.01,.63,.41,.13);
 add('console-screen','signal',-.98,deck+1.2,.095,.48,.28,.045);
 add('chair-seat','darkwood',-.8,deck+.47,-.86,.56,.10,.52);
 add('chair-stem','metal',-.8,deck+.23,-.86,.15,.44,.15,'drum');
 add('chair-foot','metal',-.8,deck+.04,-.86,.46,.07,.44,'drum');
 add('chair-back','tealpanel',-.8,deck+.84,-1.12,.56,.47,.10);
 const sx=-w*.23,sz=-front+.46,sw=w*.38;
 add('shelf-back','darkwood',sx,deck+1.24,sz-.30,sw,2.45,.16);
 for(const s of [-1,1])add('shelf-side','darkwood',sx+s*sw*.49,deck+1.24,sz,.16,2.45,.59);
 for(const y of [.25,.97,1.69,2.41])add('shelf-board','bronze',sx,deck+y,sz,sw,.09,.63);
 for(let k=0;k<6;k++){
  const x=sx-sw*.35+k*sw*.13;
  add('archive-volume',k%3===0?'cream':k%3===1?'jade':'darktile',x,deck+.53+(k%2)*.77,sz+.10,.18,.45-(k%3)*.045,.36);
  add('archive-band','bronze',x,deck+.42+(k%2)*.77,sz+.30,.15,.045,.025);
 }
 add('shelf-strip','lamp',sx,deck+2.32,sz+.27,sw*.90,.06,.07);
 add('display-cabinet','darktile',w*.23,deck+.57,-front+.52,w*.30,1.12,.83);
 add('display-face','tealpanel',w*.23,deck+.58,-front+1.0,w*.27,.73,.08);
 add('display-handle','bronze',w*.23,deck+.68,-front+1.06,.40,.07,.06);
 add('interior-counter','wood',w*.23,deck+1.15,-front+.52,w*.32,.08,.86);
 add('pendant-stem','metal',0,ceiling-.35,-.25,.07,.5,.07);
 add('pendant-shade',coat,0,ceiling-.64,-.25,.74,.22,.74,'drum');
 add('pendant-diffuser','lamp',0,ceiling-.76,-.25,.57,.08,.57,'drum');
 if(stage>=3){
 const ux=-w*.27,uz=-front-.26;
 add('utility-casing','metal',ux,deck+.83,uz,1.26,1.5,.42);
 for(let i=0;i<5;i++)add('utility-louver','chalk',ux,deck+.42+i*.20,uz-.27,1.06,.08,.12);
 add('utility-conduit','bronze',ux-.62,deck+1.68,uz,.11,1.75,.11);
 add('service-indicator','signal',ux+.42,deck+1.45,uz-.27,.16,.14,.06);
 }
}