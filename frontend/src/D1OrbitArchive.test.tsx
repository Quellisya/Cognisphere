import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import UniverseScene from './V2RUniverseScene'
import type {SceneBody} from './V2RSceneModel'

// Test the real orbit navigation markup and fallback, not a fabricated GPU frame.
vi.mock('three',async original=>({...await original<typeof import('three')>(),
  WebGLRenderer:class{constructor(){throw Error('No WebGL2 in CPU test')}}}))
afterEach(cleanup)

const galaxy:SceneBody={id:'domain',name:'系统星系',kind:'星系',parent:'',x:10,y:20,color:'#88ccff'}
const planet:SceneBody={...galaxy,id:'target',name:'缓存行星',kind:'天体',celestial:'行星',parent:galaxy.id,
  environmentRecipe:{version:1,visualType:'wetland-archipelago',seed:1875}}
const moon:SceneBody={...planet,id:'satellite',name:'缓存卫星',celestial:'卫星',parent:planet.id,environmentRecipe:undefined}
const archive:SceneBody={...planet,archived:true}

test('an archived branch leaves the active orbit, then restores with the original identity and recipe',()=>{
  const onClose=vi.fn()
  const view=render(<UniverseScene bodies={[galaxy,archive,moon]} focusId={planet.id} onClose={onClose}/>)
  expect(screen.getByTestId('v2r-universe-scene').getAttribute('data-scope-id')).toBe('')
  expect(view.container.querySelector('[data-body-id="target"], [data-body-id="satellite"]')).toBeNull()
  view.rerender(<UniverseScene bodies={[galaxy,planet,moon]} focusId={planet.id} onClose={onClose}/>)
  fireEvent.click(view.container.querySelector('[data-body-id="domain"]')!)
  const target=screen.getByRole('button',{name:'缓存行星 · 行星'})
  expect(target.getAttribute('data-body-id')).toBe(planet.id)
  fireEvent.click(target)
  expect(view.container.querySelector('[data-planet-visual-type]')?.getAttribute('data-planet-environment-seed')).toBe('1875')
})
