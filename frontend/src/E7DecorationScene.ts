import * as T from 'three'

/** Genuine purchased/applied decorations are a separate visual layer.
 * These fixed cosmetic keys cannot change a building's identity, stage,
 * authored model, terrain material or the ordinary freely editable palette. */
export type E7DecorationAppearance={placementId:string;itemId:string;kind:'style'|'entity';appearanceKey:'aurora-trim'|'star-beacon';slot?:number|null}
export function decorationAppearance(v:unknown):v is E7DecorationAppearance{
 if(!v||typeof v!=='object')return false
 const r=v as Record<string,unknown>
 return typeof r.placementId==='string'&&!!r.placementId&&typeof r.itemId==='string'&&!!r.itemId&&((r.kind==='style'&&r.appearanceKey==='aurora-trim'&&r.slot==null)||(r.kind==='entity'&&r.appearanceKey==='star-beacon'&&Number.isInteger(r.slot)&&Number(r.slot)>=0&&Number(r.slot)<4))
}
/** Small optional low-poly accents; every object is bound to a persisted
 * placement receipt and stays within the reserved 24m knowledge plot. */
export function makeE7DecorationScene(values:readonly E7DecorationAppearance[]=[]){
 const root=new T.Group();root.name='purchased-knowledge-decorations';root.userData.decorativeOnly=true
 const seen=new Set<string>(),slots=new Set<number>();let style=false
 for(const v of values){
  if(!decorationAppearance(v)||seen.has(v.placementId))continue
  const group=new T.Group();group.name=v.appearanceKey;group.userData={decorativeOnly:true,placementId:v.placementId,itemId:v.itemId,kind:v.kind}
  if(v.kind==='style'){
   if(style)continue;style=true
   const ringGeometry=new T.RingGeometry(9.28,9.55,8);ringGeometry.rotateX(-Math.PI/2)
   const ring=new T.Mesh(ringGeometry,new T.MeshBasicMaterial({color:0xa4f6e1,side:T.DoubleSide,transparent:true,opacity:.74,depthWrite:false}))
   ring.position.y=.16;group.add(ring)
  }else{
   const slot=v.slot!;if(slots.has(slot))continue;slots.add(slot)
   const locations:[[number,number],[number,number],[number,number],[number,number]]=[[-9,-9],[9,-9],[-9,9],[9,9]]
   const [x,z]=locations[slot];group.position.set(x,.16,z)
   const base=new T.Mesh(new T.CylinderGeometry(.58,.85,.45,6),new T.MeshStandardMaterial({color:0x344959,roughness:.56,metalness:.38}));base.position.y=.225
   const post=new T.Mesh(new T.CylinderGeometry(.18,.32,1.28,6),new T.MeshStandardMaterial({color:0xc8a365,roughness:.46,metalness:.45}));post.position.y=1.08
   const lens=new T.Mesh(new T.OctahedronGeometry(.49,0),new T.MeshBasicMaterial({color:0xa5ffdf}));lens.position.y=2.02
   group.add(base,post,lens)
  }
  seen.add(v.placementId);root.add(group)
 }
 return root
}
export function disposeE7DecorationScene(root:T.Object3D){
 root.traverse(n=>{if(n instanceof T.Mesh){n.geometry.dispose();const mats=Array.isArray(n.material)?n.material:[n.material];for(const m of mats)m.dispose()}})
 root.removeFromParent()
}
