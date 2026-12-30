// @vitest-environment jsdom
import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {useState} from 'react'
import {C6GuideBadge,C6GuideVisual,C6_GUIDE_ID,type C6GuideForm} from './C6GuideVisual'
const lazyLoad=vi.hoisted(()=>vi.fn())
vi.mock('./C6GuideModel',()=>{lazyLoad();return {default:({form,name}:{form:string;name:string})=><canvas aria-label={name+' · '+form} data-c6-test-loaded={form}/>}})
afterEach(cleanup)
test('default icon, holographic overlay and guide name retain a single controlled visual identity and never load 3D',()=>{
 const changed=vi.fn(), enter3D=vi.fn()
 const {container,rerender}=render(<C6GuideVisual name="潮翼" form="icon" onFormChange={changed} onOpen3D={enter3D}/>)
 const node=()=>container.querySelector('[data-c6-guide-identity]')!
 expect(node().getAttribute('data-c6-guide-identity')).toBe(C6_GUIDE_ID);expect(node().getAttribute('data-c6-guide-form')).toBe('icon')
 expect(screen.getByRole('img',{name:'潮翼 · 简化图标'})).toBeTruthy()
 const solid=screen.getByRole('button',{name:'实体向导'})
 expect(solid.getAttribute('disabled')).not.toBeNull()
 const hint=document.getElementById(solid.getAttribute('aria-describedby')!)!
 expect(hint.textContent).toContain('实体向导仅在个人宇宙的三维星图向导中可用')
 expect(hint.textContent).toContain('再打开场景向导选择实体')
 const entry=screen.getByRole('button',{name:'进入三维探索'}) as HTMLButtonElement
 expect(entry.disabled).toBe(false);entry.focus();expect(document.activeElement).toBe(entry)
 expect(enter3D).not.toHaveBeenCalled();expect(lazyLoad).not.toHaveBeenCalled()
 fireEvent.click(entry);expect(enter3D).toHaveBeenCalledTimes(1);expect(changed).not.toHaveBeenCalled()
 expect(node().getAttribute('data-c6-guide-form')).toBe('icon')
 fireEvent.click(screen.getByRole('button',{name:'全息投影'}));expect(changed).toHaveBeenCalledWith('hologram')
 expect(node().getAttribute('data-c6-guide-form')).toBe('icon') // externally controlled, actual handler owns selection
 rerender(<C6GuideVisual name="新名称" form="hologram" onFormChange={changed}/>)
 expect(node().getAttribute('data-c6-guide-identity')).toBe(C6_GUIDE_ID)
 expect(screen.getByRole('img',{name:'新名称 · 全息投影'})).toBeTruthy()
 expect(screen.getByRole('button',{name:'全息投影'}).getAttribute('aria-pressed')).toBe('true')
 fireEvent.click(screen.getByRole('button',{name:'全息投影'}));expect(changed).toHaveBeenCalledTimes(1)
 rerender(<C6GuideVisual name="新名称" form="solid" onFormChange={changed}/>)
 expect(node().getAttribute('data-c6-guide-requested-form')).toBe('solid')
 expect(node().getAttribute('data-c6-guide-form')).toBe('icon')
 expect(container.querySelector('canvas')).toBeNull();expect(lazyLoad).not.toHaveBeenCalled()
})
test('explicit form in permitted 3D host lazy-loads D2 model only after selection; icon always unloads',async()=>{
 function Host(){
  const [form,setForm]=useState<C6GuideForm>('icon')
  return <div><textarea aria-label="草稿" defaultValue="保留真实草稿"/><C6GuideVisual name="认知向导" form={form} allow3D onFormChange={setForm}/></div>
 }
 const {container}=render(<Host/>)
 expect(container.querySelector('canvas')).toBeNull();expect(lazyLoad).not.toHaveBeenCalled()
 expect(screen.queryByRole('button',{name:'进入三维探索'})).toBeNull()
 expect(screen.getByRole('button',{name:'实体向导'}).getAttribute('aria-describedby')).toBeNull()
 const original=screen.getByRole('textbox',{name:'草稿'})
 fireEvent.change(original,{target:{value:'新的草稿，不受视觉控制'}})
 fireEvent.click(screen.getByRole('button',{name:'实体向导'}))
 await waitFor(()=>expect(container.querySelector('[data-c6-test-loaded="solid"]')).not.toBeNull())
 expect(lazyLoad).toHaveBeenCalledTimes(1)
 expect((screen.getByRole('textbox',{name:'草稿'}) as HTMLTextAreaElement).value).toBe('新的草稿，不受视觉控制')
 fireEvent.click(screen.getByRole('button',{name:'全息投影'}))
 await waitFor(()=>expect(container.querySelector('[data-c6-test-loaded="hologram"]')).not.toBeNull())
 fireEvent.click(screen.getByRole('button',{name:'简化图标'}))
 expect(container.querySelector('canvas')).toBeNull()
 expect(container.querySelector('[data-c6-guide-form="icon"]')).not.toBeNull()
 expect(container.querySelector('[data-c6-guide-identity]')?.getAttribute('data-c6-guide-identity')).toBe(C6_GUIDE_ID)
})
test('compact A7 icon adaptation provides an explicit accessible name and no model or side effects',()=>{
 const {container}=render(<div><C6GuideBadge name="潮翼"/><C6GuideBadge decorative/></div>)
 expect(screen.getByRole('img',{name:'潮翼 · 简化图标'})).toBeTruthy()
 expect(container.querySelectorAll('svg')).toHaveLength(2)
 expect(container.querySelectorAll('canvas')).toHaveLength(0)
 expect(container.querySelector('[aria-hidden=true]')).not.toBeNull()
 const gradients=[...container.querySelectorAll('linearGradient')].map(x=>x.id)
 expect(new Set(gradients).size).toBe(gradients.length)
})

test('production D2 icon is a two-dimensional static resource with original inline fallback if it fails',()=>{
 const {container,rerender}=render(<C6GuideBadge name="青穹"/>)
 const svg=container.querySelector('svg')!,icon=svg.querySelector('image')!
 expect(icon.getAttribute('href')).toBe('/d2-guide/guide-icon.svg')
 expect(svg.getAttribute('data-c6-guide-icon-state')).toBe('loading')
 expect(svg.querySelectorAll('path').length).toBeGreaterThan(0)
 fireEvent.load(icon)
 expect(svg.getAttribute('data-c6-guide-icon-state')).toBe('loaded')
 expect(svg.querySelectorAll('path')).toHaveLength(0)
 expect(container.querySelector('canvas')).toBeNull()
 rerender(<C6GuideBadge key="failed" name="青穹"/>)
 const failed=container.querySelector('svg')!
 fireEvent.error(failed.querySelector('image')!)
 expect(failed.getAttribute('data-c6-guide-icon-state')).toBe('error')
 expect(failed.querySelector('image')).toBeNull()
 expect(failed.querySelectorAll('path').length).toBeGreaterThan(0)
 expect(screen.getByRole('img',{name:'青穹 · 简化图标'})).toBe(failed)
})