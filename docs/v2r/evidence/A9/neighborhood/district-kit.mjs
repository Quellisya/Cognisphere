// Editable architectural kit; coordinates are relative to the centre of one A8 parcel, metres.
export const archetypes=['terrace','observatory','market','exchange','forum','cargo'];
export const palette={
  ceramic:[0xe3daca,.65,.08],chalk:[0xc6c4b7,.70,.08],stone:[0xacaa9b,.8,.08],
  metal:[0x38505a,.36,.58],roof:[0x396e75,.49,.42],copper:[0xaf875d,.44,.46],
  waterglass:[0x75b9bf,.26,.32],recess:[0x263d48,.64,.12],lamp:[0xffcd88,.52,.18],
  soil:[0x6c6e59,.9,0],leaf:[0x63866c,.9,0],wood:[0x9e7960,.68,.03],tile:[0xc7baa6,.74,.06]
};
export function archetype(l){let [i,j]=l.id.split('.').slice(-2).map(Number);
 return ({harbor:['cargo','market','cargo','forum','market'],workshop:['exchange','cargo','market','exchange','observatory'],
 courtyard:['terrace','forum','terrace','observatory','terrace'],archive:['observatory','forum','terrace','market','exchange']})[l.type][(i*7+j*11)%5];}
// [detail(0=structural for every distance), material, shape, x, y, z, w, h, d, yaw, pitch, roll]
export function parcel(l){const type=archetype(l),w=l.w,d=l.d,h=l.h,rows=[];let dt=0;
 const p=(m,shape,x,y,z,a,b,c,ry=0,rx=0,rz=0)=>{if(Math.min(a,b,c)<=0)throw Error('invalid dimension'); rows.push([dt,m,shape,x,y,z,a,b,c,ry,rx,rz]);};
 const b=(m,x,y,z,a,ht,c,rz=0)=>p(m,'box',x,y,z,a,ht,c,0,0,rz);
 const drum=(m,x,y,z,a,b,c)=>p(m,'drum',x,y,z,a,b,c);
 const pitched=(x,y,z,a,bh,c)=>p('roof','gable',x,y,z,a,bh,c);
 const half=(m,x,y,z,a,b,c)=>p(m,'dome',x,y,z,a,b,c);
 const frame=(x,y,z,a,hh)=>{b('recess',x,y,z,a,hh,.18);b('waterglass',x,y+.06,z+.11,a*.77,hh*.75,.17);};
 const setDetail=(n,fn)=>{const prev=dt;dt=n;fn();dt=prev;};
 const glazedWall=(x,z,a,hh,y=0,c=5)=>{ // open hall; interior furniture visible between actual piers
   b('tile',x,y+.20,z,a,.4,c);b('chalk',x,y+hh/2,z-c*.47,a,hh,c*.06);
   for(const k of [-1,1])b('ceramic',x+k*a*.475,y+hh*.46,z,c*.13,hh*.92,c);
   for(const k of [-.36,-.12,.12,.36])b('copper',x+a*k,y+hh*.46,z+c*.48,.23,hh*.92,.25);
   b('roof',x,y+hh-.15,z,a+.38,.4,c+.45);b('lamp',x,y+hh-.40,z+c*.25,a*.84,.16,.25);
   setDetail(1,()=>{for(const k of [-.24,.24]){b('metal',x+k*a,y+.7,z,.4,1.05,.4);b('wood',x+k*a,y+1.26,z,a*.27,.18,c*.30);b('lamp',x+k*a,y+1.57,z,.62,.42,.55)}});
 };
 const planted=(x,y,z,a,c)=>{b('ceramic',x,y+.20,z,a,.4,c);b('soil',x,y+.41,z,a*.9,.07,c*.87);for(const k of [-.28,.27])half('leaf',x+a*k,y+.9,z,a*.43,1.0,c*.84);};
 if(type==='terrace'){
  const fl=h/4;for(let k=0;k<3;k++){const a=w*(.79-.14*k),c=d*(.69-.12*k),x=(-.04+.045*k)*w,z=(-.05-.055*k)*d,y=fl*k;
    b(k?'ceramic':'chalk',x,y+fl/2,z,a,fl,c);b('roof',x,y+fl+.16,z,a+.65,.32,c+.65);
    for(const side of [-1,1]){const sz=z+side*c*.503;b('recess',x,y+fl*.60,sz,a*.85,fl*.42,.17);
    for(const q of [-.31,-.104,.104,.31])b('waterglass',x+q*a,y+fl*.60,sz+side*.11,a*.179,fl*.29,.15);}
    setDetail(1,()=>{for(const side of [-1,1]){b('recess',x+a*.505*side,y+fl*.55,z,.22,fl*.30,c*.63);b('copper',x,y+fl+.68,z+c*.51,a+.5,.15,.14);for(let n=-1;n<=1;n++)b('metal',x+n*a*.43,y+fl+.44,z+c*.51,.12,.66,.12)}planted(x-a*.23,y+fl+.30,z+c*.40,a*.3,c*.13);});}
  b('chalk',w*.33,h*.47,-d*.22,w*.19,h*.94,d*.31);b('roof',w*.33,h*.945,-d*.22,w*.215,.43,d*.34);
  glazedWall(-.08*w,.32*d,w*.49,Math.min(fl*.83,5.8),0,d*.26);
 }else if(type==='observatory'){
  const x=-w*.15,z=-d*.1;drum('stone',x,h*.11,z,w*.62,h*.22,d*.66);drum('ceramic',x,h*.39,z,w*.48,h*.42,d*.52);
  for(const k of [.26,.51,.59])drum('metal',x,h*k,z,w*.51,.45,d*.55);
  drum('waterglass',x,h*.66,z,w*.49,h*.13,d*.54);drum('copper',x,h*.735,z,w*.54,.44,d*.59);
  half('roof',x,h*.85,z,w*.54,h*.24,d*.59);b('copper',x,h*.967,z,w*.018,h*.12,.27);
  b('chalk',w*.24,h*.18,-d*.13,w*.34,h*.36,d*.61);
  for(let k=-1;k<=1;k++)pitched(w*(.24+.091*k),h*.40,-d*.14,w*.095,h*.085,d*.57);
  glazedWall(w*.06,d*.28,w*.55,Math.min(6,h*.31),0,d*.28);
 }else if(type==='market'){
  for(let k=-1;k<=1;k++){const a=w*.274,x=k*a;
   glazedWall(x,-d*.055,a-.4,h*.58,0,d*.61);
   pitched(x,h*.70,-d*.055,a+.32,h*.25,d*.66);
   setDetail(1,()=>{b('wood',x,1.10,d*.21,a*.67,.28,1.1);for(const t of [-.21,.18])b('copper',x+t*a,1.43,d*.23,.53,.38,.48)});
  }b('roof',0,h*.42,d*.32,w*.88,.31,d*.19);
  for(const k of [-.42,-.14,.14,.42])b('copper',w*k,h*.21,d*.405,.28,h*.42,.28);
 }else if(type==='exchange'){
  b('stone',0,.55,0,w*.89,1.1,d*.78);
  for(const k of [-1,1]){const x=w*.225*k,z=-d*.09,hh=h*(k<0?.82:.64),y=1.03;
   drum('metal',x,y+.55,z,w*.38,1.1,d*.48);drum('chalk',x,y+hh*.48,z,w*.31,hh*.86,d*.39);
   for(const t of [.13,.42,.69,.88])drum('copper',x,y+hh*t,z,w*.33,.34,d*.406);
   half('roof',x,y+hh*.958,z,w*.323,hh*.145,d*.399);b('metal',x,y+hh*.65,z+d*.20,.48,hh*.68,.54);
  }b('metal',0,h*.50,-d*.1,w*.23,.80,.72);glazedWall(w*.09,d*.295,w*.50,Math.min(4.5,h*.29),0,d*.24);
 }else if(type==='forum'){
  const hh=h*.51,a=w*.81,c=d*.68;glazedWall(0,-d*.025,a,hh,0,c);
  const cy=h*.63;b('waterglass',0,cy,-d*.06,a*.8,h*.18,c*.51);pitched(0,h*.79,-d*.06,a*.86,h*.20,c*.59);
  for(const k of [-.37,-.12,.12,.37]){b('ceramic',k*w,hh*.38,d*.32,.65,hh*.76,.68);
   b('ceramic',k*w,hh*.87,d*.30,.60,hh*.4,.74,k<0?-.23:.23);}
  setDetail(1,()=>{for(const k of [-.27,0,.27]){b('wood',k*w,.65,d*.18,2.5,.36,.8);b('metal',k*w,.3,d*.18,.75,.6,.4);}});
 }else if(type==='cargo'){
  b('chalk',-w*.10,h*.24,-d*.12,w*.63,h*.48,d*.57);pitched(-w*.10,h*.556,-d*.12,w*.70,h*.145,d*.61);
  for(const x of [-.38,.38]){b('metal',w*x,h*.44,d*.23,.86,h*.88,1.25);b('copper',w*x,1.2,d*.23,1.40,2.4,1.65);}
  b('roof',0,h*.895,d*.23,w*.86,.82,1.65);b('copper',0,h*.95,d*.23,w*.86,.31,1.75);
  b('metal',w*.09,h*.855,d*.23,1.4,.70,1.5);b('metal',w*.09,h*.66,d*.23,.17,h*.35,.18);
  b('copper',w*.099,h*.492,d*.23,.61,.36,.4);
  for(const [x,z] of [[-.33,.30],[-.22,.35],[.27,.31]])b('wood',w*x,.74,d*z,2.2,1.48,1.7);
 }
 // Side/reverse functional detailing. Each facade follows its own mass rather than painting the lot boundary.
 setDetail(1,()=>{
  if(type==='market'){for(const k of [-1,0,1]){const x=w*.274*k;
   for(const t of [-.22,0,.22]){b('wood',x+t*w*.274,1.34,d*.20,w*.274*.19,.40,.88);b('lamp',x+t*w*.274,1.55,d*.197,w*.274*.15,.1,.68);}
   b('metal',x,h*.33,-d*.355,w*.18,h*.36,.32);for(let n=0;n<5;n++)b('chalk',x,h*(.19+n*.064),-d*.365,w*.175,.12,.26);
   b('copper',x,h*.59,-d*.36,w*.253,.15,.40);
  }for(const s of [-1,1])for(const t of [-.25,-.10,.05]){b('metal',s*w*.416,h*.36,d*t,.3,h*.24,d*.115);b('waterglass',s*(w*.416+.16),h*.36,d*t,.14,h*.19,d*.09);}
  }else if(type==='forum'){for(const side of [-1,1]){for(const t of [-.23,-.07,.09,.21]){b('metal',side*w*.408,h*.33,d*t,.32,h*.24,d*.105);b('waterglass',side*(w*.408+.17),h*.33,d*t,.12,h*.195,d*.091);b('ceramic',side*w*.419,h*.22,d*(t-.052),.8,h*.46,.45);}
   for(const k of [-.27,0,.27])b('copper',k*w,h*.635,-d*.238,.22,h*.18,.26);}
   for(const k of [-.29,0,.29]){b('metal',k*w,h*.30,-d*.369,w*.21,h*.19,.23);b('waterglass',k*w,h*.31,-d*.377,w*.185,h*.13,.20);}
  }else if(type==='observatory'){const sx=w*.418;for(const t of [-.32,-.14,.04]){b('metal',sx,h*.225,d*t,.26,h*.14,d*.13);b('waterglass',sx+.16,h*.225,d*t,.15,h*.11,d*.1);}
   for(const x of [-.29,-.18,-.07]){b('ceramic',x*w,h*.39,-d*.348,.4,h*.25,.46);}
   b('metal',w*.25,1.50,-d*.44,w*.18,2.9,.27);b('copper',w*.25,3.08,-d*.45,w*.22,.23,.6);
   for(const k of [-.075,0,.075])b('copper',w*(.25+k),h*.65,-d*.07,.16,h*.34,.22);
  }else if(type==='exchange'){
   for(const k of [-1,1]){const x=k*.225*w,hh=h*(k<0?.82:.64);for(const t of [-.30,0,.30]){const zz=-d*.09+t*d*.32;b('copper',x+k*w*.14,hh*.49,zz,.22,hh*.64,.22);}
    b('metal',x,1.4,-d*.32,.56,.67,2.4);b('copper',x,1.4,-d*.35,.76,.80,.28);}
   b('metal',0,1.4,-d*.36,w*.47,.59,.55);b('metal',0,1.7,-d*.37,1.3,1.65,1.0);
   for(let n=0;n<4;n++)b('ceramic',w*.09,2.1+.32*n,d*.18,w*.35,.15,.22);
  }else if(type==='cargo'){
   const x=-.08*w;b('metal',x,h*.205,d*.170,w*.37,h*.385,.45);for(let n=0;n<8;n++)b('chalk',x,h*(.046+n*.043),d*.185,w*.35,.20,.24);
   b('metal',x,h*.22,-d*.411,w*.38,h*.41,.46);for(let n=0;n<8;n++)b('chalk',x,h*(.053+n*.046),-d*.425,w*.35,.17,.18);
   for(const s of [-1,1])for(const k of [-.25,-.09,.06]){let xx=w*(-.10+s*.315);b('metal',xx+s*.10,h*.36,k*d,.18,h*.13,d*.105);b('waterglass',xx+s*.21,h*.36,k*d,.11,h*.092,d*.087);}
   for(const s of [-1,1]){const a=w*.13,ht=h*.22; b('metal',s*w*.31,h*.76,d*.24,.31,Math.hypot(a,ht),.50,-s*Math.atan2(a,ht));}
  }else if(type==='terrace'){for(const s of [-1,1]){const xx=w*.33+s*w*.098;for(const t of [.28,.50,.72])b('waterglass',xx,h*t,-d*.22,.21,h*.12,d*.16);}
    b('metal',w*.33,h*.48,-d*.381,w*.088,h*.80,.25);for(let n=0;n<9;n++)b('copper',w*.33,h*(.13+n*.086),-d*.390,w*.095,.12,.12);
  }
 });
 // Public facing porch: readable stair noses, rain awning, path and planter. On the back, a separate service portal and ventilation.
 setDetail(1,()=>{for(let i=0;i<3;i++)b('tile',0,.10+i*.10,d*(.475-.022*i),w*.33,.20+i*.20,d*.05);
 b('roof',0,Math.min(3.5,h*.30),d*.365,w*.35,.30,d*.09);
 for(const s of [-1,1]){b('copper',w*.158*s,Math.min(1.68,h*.145),d*.381,.18,Math.min(3.36,h*.29),.18);b('lamp',w*.18*s,1.7,d*.41,.18,.45,.18);}
 const bz=-d*({terrace:.397,cargo:.407,exchange:.36,market:.362,observatory:.434,forum:.367}[type]);
 frame(w*.16,1.65,bz,Math.max(2,w*.13),2.7); // rear access (see rear-facing slats below)
 for(let k=0;k<4;k++)b('metal',w*.16,1.2+.22*k,bz-.12,w*.115,.10,.22);
 b('metal',-w*.21,.96,bz-.45,2.4,1.9,1);for(let k=0;k<4;k++)b('chalk',-w*.21,.46+.26*k,bz-1.01,1.85,.10,.11);
 planted(w*.34,.03,d*.40,w*.17,d*.12);});
 return {id:l.id,type,rows};
}