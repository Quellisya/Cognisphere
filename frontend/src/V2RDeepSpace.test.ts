import {expect,test} from 'vitest'
import * as T from 'three'
import {createDeepSpaceBackdrop} from './V2RDeepSpace'

test('original A10 star layers + A2 dust mount as purely decorative, deterministic geometry with distinct orbit coverage',()=>{
 const a=createDeepSpaceBackdrop(true),b=createDeepSpaceBackdrop(true),orbit=createDeepSpaceBackdrop(false)
 expect(a.userData.decorativeOnly).toBe(true)
 expect(a.children.map(x=>x.name)).toEqual(['A10 star layer 0','A10 star layer 1','A10 star layer 2','A10 diffuse filaments','A2 distant dust'])
 const clouds=a.children.slice(0,4) as T.InstancedMesh[]
 expect(clouds.map(c=>c.count)).toEqual([1300,1300,95,4900])
 expect((a.children[4] as T.Points).geometry.attributes.position.count).toBe(440)
 expect(Array.from(clouds[0].instanceMatrix.array)).toEqual(Array.from((b.children[0] as T.InstancedMesh).instanceMatrix.array))
 expect(Array.from(clouds[0].instanceMatrix.array)).not.toEqual(Array.from((orbit.children[0] as T.InstancedMesh).instanceMatrix.array))
 for(const root of [a,b,orbit])root.traverse(o=>expect(Object.hasOwn(o.userData,'entityId')).toBe(false))
})
