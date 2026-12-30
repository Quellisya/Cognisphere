import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,render,screen,waitFor} from '@testing-library/react'
import * as Three from 'three'
import GrowthCeremony3D from './GrowthCeremony3D'
vi.mock('three',async importOriginal=>{
 const actual=await importOriginal<typeof Three>()
 class WebGLRenderer {
  domElement=document.createElement('canvas')
  info={render:{calls:0}}
  setPixelRatio(){}
  setSize(w:number,h:number){this.domElement.width=w;this.domElement.height=h}
  render(scene:Three.Scene){let n=0;scene.traverse(o=>{if(o instanceof actual.Mesh){n++;(o.onAfterRender as ()=>void)()}});this.info.render.calls=n}
  dispose(){}
 }
 return {...actual,WebGLRenderer}
})
vi.mock('three/examples/jsm/loaders/GLTFLoader.js',()=>({GLTFLoader:class {
 async loadAsync(){
  const scene=new Three.Group();scene.name='assembly'
  scene.add(new Three.Mesh(new Three.BoxGeometry(1,1,1),new Three.MeshBasicMaterial()))
  return {scene,animations:[new Three.AnimationClip('Research_Assembly',5.8,[])]}
 }
}}))
afterEach(()=>{cleanup();vi.restoreAllMocks();vi.unstubAllGlobals()})
test('first genuine mesh callback releases status but React cannot clear independently mounted canvas',async()=>{
 vi.stubGlobal('ResizeObserver',class{observe(){}disconnect(){}})
 vi.spyOn(HTMLElement.prototype,'getBoundingClientRect').mockReturnValue({width:600,height:300,x:0,y:0,top:0,bottom:300,left:0,right:600,toJSON:()=>({})})
 const ready=vi.fn();const component=render(<GrowthCeremony3D fraction={.15} onReady={ready}/>)
 const mount=screen.getByTestId('ceremony-3d-render-host')
 await waitFor(()=>expect(mount.dataset.cerDrawn).toBe('true'))
 expect(ready).toHaveBeenCalledTimes(1)
 expect(screen.queryByRole('status')).toBeNull()
 const canvas=mount.querySelector('canvas');expect(canvas).toBeTruthy();expect(canvas?.isConnected).toBe(true)
 component.rerender(<GrowthCeremony3D fraction={.6} onReady={ready}/>)
 await waitFor(()=>expect(Number(mount.dataset.cerTime)).toBeGreaterThan(3))
 expect(mount.querySelector('canvas')).toBe(canvas);expect(ready).toHaveBeenCalledTimes(1)
 component.unmount();expect(canvas?.isConnected).toBe(false)
})
test('context loss surfaces explicit fallback instead of an unlabelled empty plate',async()=>{
 vi.stubGlobal('ResizeObserver',class{observe(){}disconnect(){}})
 vi.spyOn(HTMLElement.prototype,'getBoundingClientRect').mockReturnValue({width:600,height:300,x:0,y:0,top:0,bottom:300,left:0,right:600,toJSON:()=>({})})
 render(<GrowthCeremony3D fraction={.2} onReady={()=>{}}/>)
 const mount=screen.getByTestId('ceremony-3d-render-host')
 await waitFor(()=>expect(mount.dataset.cerDrawn).toBe('true'))
 await import('@testing-library/react').then(({fireEvent})=>fireEvent(mount.querySelector('canvas')!,new Event('webglcontextlost',{cancelable:true})))
 expect(mount.dataset.cerDrawn).toBe('false');expect(screen.getByRole('status').textContent).toContain('切回二维展演')
})
