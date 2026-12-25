import { afterEach, expect, test } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import App from './LegacyApp'

afterEach(cleanup)

function openMap() {
  render(<App />)
  fireEvent.click(screen.getByText('体验演示宇宙'))
  return screen.getByRole('region', { name: '知识星图' })
}

test('拖动背景平移全景，拖动天体不改变位置', () => {
  const map = openMap()
  function drag(target: HTMLElement) {
    fireEvent.pointerDown(target, { pointerId: 1, clientX: 10, clientY: 10 })
    fireEvent.pointerMove(map, { pointerId: 1, clientX: 30, clientY: 50 })
    fireEvent.pointerUp(map, { pointerId: 1 })
  }
  drag(map)
  const sky = screen.getByRole('group', { name: '全景' })
  expect(sky.style.transform).toContain('translate(20px, 40px)')
  const planet = screen.getByRole('img', { name: /三棱镜/ })
  drag(planet)
  expect(sky.style.transform).toContain('translate(20px, 40px)')
})

test('滚轮连续放大，输入时 Home 保留镜头，退出输入后 Home 复位', () => {
  const map = openMap()
  const sky = screen.getByRole('group', { name: '全景' })
  const initial = sky.style.transform
  fireEvent.wheel(map, { deltaY: -100 })
  const zoom = sky.style.transform
  expect(zoom).not.toBe(initial)
  fireEvent.keyDown(screen.getByLabelText('统一输入'), { key: 'Home' })
  expect(sky.style.transform).toBe(zoom)
  fireEvent.keyDown(window, { key: 'Home' })
  expect(sky.style.transform).toBe(initial)
})

test('双击进入模块，返回恢复镜头，键盘也能进入并回全景', () => {
  const map = openMap()
  const sky = screen.getByRole('group', { name: '全景' })
  const initial = sky.style.transform
  fireEvent.wheel(map, { deltaY: -80 })
  const zoom = sky.style.transform
  const planet = screen.getByRole('img', { name: /三棱镜/ })
  fireEvent.doubleClick(planet)
  expect(screen.getByRole('group', { name: '三棱镜模块' })).toBeTruthy()
  expect(sky.style.transform).not.toBe(zoom)
  fireEvent.click(screen.getByRole('button', { name: '返回全景' }))
  expect(sky.style.transform).toBe(zoom)
  fireEvent.keyDown(planet, { key: 'Enter', shiftKey: true })
  expect(screen.getByRole('group', { name: '三棱镜模块' })).toBeTruthy()
  fireEvent.keyDown(window, { key: 'Home' })
  expect(sky.style.transform).toBe(initial)
  expect(screen.queryByText('返回全景')).toBeNull()
})
