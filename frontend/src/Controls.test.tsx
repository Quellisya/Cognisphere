import { afterEach, expect, test } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import App from './LegacyApp'

afterEach(cleanup)

test('方向键切换空间，关闭浮层后焦点回到入口', () => {
  render(<App />)
  fireEvent.click(screen.getByText('进入空白宇宙'))
  const map = screen.getByRole('button', { name: '知识星图' })
  map.focus()
  fireEvent.keyDown(map, { key: 'ArrowRight' })
  const plan = screen.getByRole('button', { name: '探索计划' })
  expect(document.activeElement).toBe(plan)
  fireEvent.click(plan)
  const panel = screen.getByRole('dialog', { name: '探索计划' })
  expect(panel.contains(document.activeElement)).toBe(true)
  fireEvent.keyDown(panel, { key: 'Escape' })
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(document.activeElement).toBe(plan)
})

test('Ctrl+K 聚焦统一输入，搜索空间后保留输入与焦点', () => {
  render(<App />)
  fireEvent.click(screen.getByText('进入空白宇宙'))
  fireEvent.keyDown(window, { key: 'k', ctrlKey: true })
  const input = screen.getByRole('textbox', { name: '统一输入' })
  expect(document.activeElement).toBe(input)
  fireEvent.change(input, { target: { value: '回响' } })
  fireEvent.submit(screen.getByRole('search'))
  expect(screen.getByRole('dialog', { name: '搜索空间' }).textContent).toContain('记忆回响')
  fireEvent.click(screen.getByText('关闭'))
  expect(document.activeElement).toBe(input)
  expect(screen.getByDisplayValue('回响')).toBe(input)
})
