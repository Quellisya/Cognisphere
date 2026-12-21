import { expect, test } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { Growth, VisibleBodies } from './Growth'
import { DemoPlanets } from './DemoPlanets'

test('同一 ID 和位置在演示和个人星图上呈现相同的天体，并按 ID 选择', () => {
  const body = {id:'4', name:'三棱镜', kind:'天体' as const, parent:'', x:69, y:27, color:'#e9ae78'}
  const scene = render(<main><DemoPlanets low /></main>)
  function appearance() {
    const image = screen.getByRole('img', {name:'三棱镜 · 环状气态行星'})
    return [image.closest('li')?.style.cssText, image.style.cssText]
  }
  const demo = appearance()
  let chosen = ''
  scene.rerender(<VisibleBodies.Provider value={[body]}>
    <Growth bodies={[body]} choose={b=>chosen=b.id} notes={[]} projected={()=>false}/>
  </VisibleBodies.Provider>)
  expect(appearance()).toEqual(demo)
  const button = screen.getByRole('button', {name:'三棱镜'})
  fireEvent.click(button)
  expect(chosen).toBe('4')
  expect(button.getAttribute('aria-pressed')).toBe('true')
  scene.unmount()
})
