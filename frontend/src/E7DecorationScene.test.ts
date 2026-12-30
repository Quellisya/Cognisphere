import {expect,test} from 'vitest'
import * as T from 'three'
import {decorationAppearance,makeE7DecorationScene,disposeE7DecorationScene,type E7DecorationAppearance} from './E7DecorationScene'
const style:E7DecorationAppearance={placementId:'actual-style',itemId:'style',kind:'style',appearanceKey:'aurora-trim'}
const beacon:E7DecorationAppearance={placementId:'actual-entity',itemId:'entity',kind:'entity',appearanceKey:'star-beacon',slot:2}
test('no acquired placement means no decoration; stage/palette are not inputs',()=>{
 expect(makeE7DecorationScene().children).toHaveLength(0)
 expect(decorationAppearance({...beacon,appearanceKey:'invented-paid-palette'})).toBe(false)
 expect(decorationAppearance({...beacon,slot:4})).toBe(false)
 expect(decorationAppearance({...beacon,slot:undefined})).toBe(false)
})
test('exact style and finite beacon produce visible bounded geometry, duplicate receipts/slots cannot duplicate assets',()=>{
 const model=makeE7DecorationScene([style,style,beacon,beacon,{...beacon,placementId:'second-receipt-same-slot'}])
 expect(model.children.map(c=>c.name)).toEqual(['aurora-trim','star-beacon'])
 expect(model.children.map(c=>c.userData.placementId)).toEqual(['actual-style','actual-entity'])
 expect(model.children[1].position.toArray()).toEqual([-9,.16,9])
 const bounds=new T.Box3().setFromObject(model);expect(bounds.min.x).toBeGreaterThanOrEqual(-12);expect(bounds.max.z).toBeLessThanOrEqual(12)
 let meshes=0;model.traverse(n=>{if(n instanceof T.Mesh)meshes++});expect(meshes).toBe(4)
 disposeE7DecorationScene(model)
})
