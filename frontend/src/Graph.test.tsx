import { expect, test, vi } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'
import App from './LegacyApp'

test('从星系进入知识树，切换网络筛选关系并返回选中天体', () => {
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
  render(<App />)
  fireEvent.click(screen.getByText('体验演示宇宙'))
  fireEvent.click(screen.getByRole('button', { name: '光的折射' }))
  fireEvent.click(screen.getByText('进入光学星系'))
  const graph = within(screen.getByRole('dialog'))
  expect(graph.getByText('光学 › 三棱镜')).toBeTruthy()
  expect(graph.getByText('已选 · 光的折射')).toBeTruthy()
  fireEvent.click(graph.getByText('三棱镜'))
  fireEvent.click(graph.getByText('语义网络'))
  expect(graph.getByText('已选 · 三棱镜')).toBeTruthy()
  expect(graph.getByText('光的折射 → 先修 → 三棱镜')).toBeTruthy()
  fireEvent.change(graph.getByLabelText('关系类型'), { target: { value: '展示' } })
  expect(graph.queryByText('光的折射 → 先修 → 三棱镜')).toBeNull()
  expect(graph.getByText('三棱镜 → 展示 → 可见光谱')).toBeTruthy()
  fireEvent.click(graph.getByText('返回星图'))
  expect(screen.getByRole('heading', { name: '三棱镜' })).toBeTruthy()
  vi.unstubAllGlobals()
})
