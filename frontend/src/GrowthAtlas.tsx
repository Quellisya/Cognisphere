// Code-native architectural plate. All vertices share one axonometric lattice.
export function GrowthAtlas({stage,t,kind,from}:{stage:number;t:number;kind:string;from:number}){
 const iso=(x:number,y:number,z:number)=>[320+(x-y)*3.3,225+(x+y)*1.38-z*2.7],pts=(a:number[][])=>a.map(p=>iso(p[0],p[1],p[2]).join(',')).join(' ')
 function block(x:number,y:number,z:number,w:number,d:number,h:number,p:string[]){
 const a=[x,y,z+h],b=[x+w,y,z+h],c=[x+w,y+d,z+h],e=[x,y+d,z+h]
 return <g stroke="#152c40" strokeWidth=".65" strokeLinejoin="round"><polygon fill={p[1]} points={pts([e,c,[x+w,y+d,z],[x,y+d,z]])}/><polygon fill={p[2]} points={pts([c,b,[x+w,y,z],[x+w,y+d,z]])}/><polygon fill={p[0]} points={pts([a,b,c,e])}/></g>}
 const stone=['#b0c8c4','#5c8689','#375766'],base=['#6c98a4','#345365','#263f51'],roof=['#549eac','#286172','#20485c'],gold=['#f6d093','#c3985b','#906e4c'],glass=['#c2f3e0','#81cbca','#478e9f']
 const clamp=(x:number)=>Math.max(0,Math.min(1,x))
 const rising=kind==='build',q=(at:number,level:number)=>rising&&level>from?clamp((t-at)*4):1
 const lift=(a:number)=>({opacity:a,transform:'translateY('+(-16*(1-a))+'px)'})
 const foundation=3,roofBase=18,roofTop=24
 const frameAlpha=stage===1?1:1-q(.25,2)
 return <svg className="cer-art" viewBox="0 0 640 360" role="img" aria-label="等距建筑分层展演"><defs><pattern id="cer-grid" width="24" height="24" patternUnits="userSpaceOnUse" patternTransform="matrix(1 .42 -1 .42 320 245)"><path d="M0 24V0H24" fill="none" stroke="#7297a8" strokeWidth=".7"/></pattern></defs><rect width="640" height="360" fill="url(#cer-grid)" opacity=".3"/><ellipse cx="320" cy="260" rx="230" ry="66" fill="none" stroke="#9acaca" strokeDasharray="2 8" opacity=".55"/>
 <g transform="translate(320 223) scale(1.46) translate(-320 -223)">
 {/* Deck top z=3; stair treads descend to the base top z=1. */}
 <g style={lift(q(0,0))}>{block(-23,-19,-1,46,38,2,base)}{block(-22,-15,1,44,30,2,stone)}{Array.from({length:5},(_,i)=><g key={i}>{block(-6,15+i*.8,1,12,.8,2-i*.4,stone)}</g>)}</g>
 {/* Back wing belongs behind the main volume; it meets the same deck plane. */}
 {stage>=3&&<g style={lift(q(.43,3))}>{block(-22,-8,foundation,8,16,7,stone)}{block(-22.5,-8.5,10,9,17,1,roof)}</g>}
 {/* Columns are present while the body is still assembling, not outside a
     finished facade. Cross beams join their top plane. */}
 {stage>=1&&frameAlpha>0&&<g style={{...lift(q(.12,1)),opacity:frameAlpha*q(.12,1)}}>{[-13,0,13].map(x=>[-8,8].map(y=><g key={x+':'+y}>{block(x-.7,y-.7,foundation,1.4,1.4,14,gold)}</g>))}{block(-14,-8.7,17,28,1.4,1,gold)}{block(-14,7.3,17,28,1.4,1,gold)}{block(-14,-7.3,17,1.4,14.6,1,gold)}{block(12.6,-7.3,17,1.4,14.6,1,gold)}</g>}
 {/* The body rests directly on the deck. Glazing is a thin plane on the two
     exposed facades. Each roof course starts at the previous top. */}
 {stage>=2&&<g style={lift(q(.25,2))}>{block(-14,-9,foundation,28,18,15,base)}{Array.from({length:7},(_,i)=><g key={i}>{block(-12+i*3.7,9,5,2.6,.15,10,glass)}</g>)}{Array.from({length:4},(_,i)=><g key={i}>{block(14,-7+i*4,5,.15,2.5,10,glass)}</g>)}{block(-16,-11,roofBase,32,22,2,gold)}{block(-14,-10,20,28,20,2,roof)}{block(-11,-7,22,22,14,2,roof)}</g>}
 {/* Near wing occludes only the near lower facade, not the main roof. */}
 {stage>=3&&<g style={lift(q(.43,3))}>{block(14,-8,foundation,8,16,9,stone)}{block(13.5,-8.5,12,9,17,1,roof)}</g>}
 {/* Crown, cornice and mast meet exactly at z=24,31,32. */}
 {stage>=4&&<g style={lift(q(.58,4))}>{block(-4,-4,roofTop,8,8,7,glass)}{block(-5,-5,31,10,10,1,gold)}{block(-.5,-.5,32,1,1,6,gold)}</g>}
 </g>
 {kind==='revive'&&<ellipse cx="320" cy="255" rx={75+90*t} ry={22+32*t} fill="none" stroke="#91ead4" opacity={1-t*.65}/>}
 </svg>
}
