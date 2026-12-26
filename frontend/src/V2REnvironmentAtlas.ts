/** D1 terrain atlas. Distances are metres in the north-pole tangent frame.
 * These are environmental recipes, never classifiers for subjects or mastery. */
import type {C4VisualType} from './C4DomainClient'
export type Tone=[number,number,number]
type Atlas={deep:Tone;shore:Tone;low:Tone;rock:Tone;high:Tone;air:number;bank:number}
const atlas:Record<C4VisualType,Atlas>={
 'temperate-coast':{deep:[.028,.14,.22],shore:[.78,.68,.45],low:[.18,.40,.26],rock:[.38,.43,.34],high:[.63,.68,.61],air:0x9dc9dd,bank:.77},
 'rocky-highland':{deep:[.04,.21,.29],shore:[.43,.43,.38],low:[.30,.38,.27],rock:[.44,.38,.39],high:[.77,.78,.76],air:0xb4bdda,bank:.61},
 'wetland-archipelago':{deep:[.035,.24,.29],shore:[.65,.67,.41],low:[.22,.45,.32],rock:[.32,.41,.29],high:[.49,.60,.42],air:0x9cd6cd,bank:.81},
 'arid-sandstone':{deep:[.05,.24,.25],shore:[.76,.60,.37],low:[.69,.45,.28],rock:[.49,.28,.19],high:[.83,.64,.45],air:0xdbc7ad,bank:.38},
 'polar-ice':{deep:[.05,.16,.24],shore:[.52,.69,.72],low:[.71,.82,.82],rock:[.46,.57,.66],high:[.89,.93,.91],air:0xb2d8ed,bank:.57},
 'volcanic-geothermal':{deep:[.05,.14,.17],shore:[.22,.26,.24],low:[.28,.29,.25],rock:[.31,.25,.23],high:[.56,.47,.42],air:0xbbb5c1,bank:.50}
}
export const environmentAtlas=(type:C4VisualType)=>atlas[type]
const sq=(n:number)=>n*n
const bump=(x:number,y:number,w:number,d:number)=>Math.exp(-sq(x/w)-sq(y/d))
/** Continuous local landforms. All families have inhabited upland at the
 * origin; outside that district bays, canyons, shoals etc have different shapes. */
function nativeRelief(type:C4VisualType,e:number,s:number,p:number,grain:number){
 const bend=Math.sin(e*.002+p), settlement=85*bump(e,s,330,300)
 switch(type){
 case 'temperate-coast':return 83+grain+175*bump(e+780,s+510,470,810)+215*bump(e-1010,s+670,500,620)-202*bump(e-190,s-865-110*bend,1170,570)-67*bump(e-1030,s-320,420,580)+24*bend
 case 'rocky-highland':{const channel=s-510-225*bend;return 65+320*(1-Math.exp(-sq(channel/410)))-148*Math.exp(-sq(channel/185))+135*bump(e+660,s+570,610,340)+28*Math.sin(s*.008+p)+grain}
 case 'wetland-archipelago':return -64+settlement+74*bump(e,s,430,480)+106*bump(e-680,s-520,235,350)+116*bump(e+800,s-500,360,185)+99*bump(e-800,s+430,270,280)+100*bump(e+490,s+860,290,400)+18*Math.sin(e*.005+s*.004+p)+grain*.55
 case 'arid-sandstone':return 125+98*Math.tanh(2.3*Math.sin(s*.005+e*.002+p))+94*bump(e+700,s+200,340,480)-245*bump(e-210,s-820,410,230)+grain*.55
 case 'polar-ice':return 160+80*Math.sin(e*.003+s*.001+p)+120*bump(e+580,s+400,500,670)-305*bump(e-600,s-400-80*bend,205,1090)+grain*.4
 case 'volcanic-geothermal':{const r=Math.hypot(e-640,s-390);return 65+290*Math.exp(-sq((r-355)/135))-156*Math.exp(-sq(r/250))+grain+24*bend}
 }
}
/** A gently graded natural terrace accommodates the pre-existing first
 * district. Rounded rectangular falloff joins the untouched bay, ridge or
 * island terrain; it has no connection to plots or progression state. */
export function localRelief(type:C4VisualType,e:number,s:number,p:number,grain:number){
 const native=nativeRelief(type,e,s,p,grain)
 if(type!=='temperate-coast'&&type!=='rocky-highland'&&type!=='wetland-archipelago')return native
 const t=Math.min(1,Math.hypot(Math.max(0,Math.abs(e)-190),Math.max(0,Math.abs(s+20)-190))/180)
 if(t===1)return native
 const transition=t*t*(3-2*t)
 const base=type==='temperate-coast'?96:type==='rocky-highland'?320:73
 const slope=type==='rocky-highland'?.014:type==='temperate-coast'?.009:.004
 const terrace=base+7*Math.sin(p)+slope*(s+20)+.004*e+grain*.018
 return terrace+(native-terrace)*transition
}
/** World-space coordinates use smooth 3-D fields so coastlines never split
 * at the date line; north-pole local relief fades before the antipode. */
export function globalRelief(type:C4VisualType,f:number,fine:number,x:number,y:number,z:number,p:number){
 const wave=Math.sin(8*x+4*z+p+2*Math.sin(4*y)),rib=Math.abs(wave)
 switch(type){
 case 'temperate-coast':return f*2650+fine*105
 case 'rocky-highland':return f*1550+450*rib-230*Math.exp(-sq(wave/.26))+fine*130
 case 'wetland-archipelago':return f*890-95+95*Math.sin(18*x+7*y+p)*Math.cos(16*z-5*y+p)+fine*75
 case 'arid-sandstone':return 120+f*1080+130*Math.tanh(3*wave)+fine*90
 case 'polar-ice':return 110+f*1300-380*Math.exp(-sq(wave/.24))+fine*55
 case 'volcanic-geothermal':{const radius=Math.sqrt(sq(wave)+sq(Math.sin(6*z-3*y+p)));return f*1300+320*Math.exp(-sq((radius-.54)/.17))-230*Math.exp(-sq(radius/.25))+fine*90}
 }
}
