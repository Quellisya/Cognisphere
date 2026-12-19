import { afterEach, expect, test } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { App } from './App'

afterEach(cleanup)

test('创造者无需登录即可进入空白宇宙', () => {
  render(<App />)
  fireEvent.click(screen.getByRole('button', { name: '进入空白宇宙' }))
  expect(screen.getByRole('heading', { name: '我的知识宇宙' })).toBeTruthy()
  expect(screen.queryAllByRole('listitem')).toHaveLength(0)
})

test('退出演示后，个人宇宙中没有示例节点', () => {
  render(<App />)
  fireEvent.click(screen.getByRole('button', { name: '体验演示宇宙' }))
  expect(screen.getAllByRole('listitem').length).toBeGreaterThan(0)
  fireEvent.click(screen.getByRole('button', { name: '退出演示' }))
  expect(screen.getByRole('heading', { name: '我的知识宇宙' })).toBeTruthy()
  expect(screen.queryAllByRole('listitem')).toHaveLength(0)
})
