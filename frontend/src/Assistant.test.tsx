import { afterEach, expect, test } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import App from './LegacyApp'

afterEach(cleanup)

test('模拟对话确认后定位天体并列出联系', async () => {
  render(<App />)
  fireEvent.click(screen.getByText('体验演示宇宙'))
  fireEvent.click(screen.getByRole('button', { name: '宇宙管理系统' }))
  screen.getByText(/模拟对话/)
  const status = screen.getByRole('status')
  expect(status.textContent).toBe('待机')
  fireEvent.click(screen.getByText('查看三棱镜的联系'))
  expect(status.textContent).toBe('处理中')
  await screen.findByText('等待确认')
  expect(screen.queryByRole('complementary')).toBeNull()
  fireEvent.click(screen.getByText('确认选择'))
  expect(status.textContent).toBe('完成')
  expect(screen.getByRole('button', {name: '三棱镜'}).getAttribute('aria-pressed')).toBe('true')
  expect(screen.getByRole('complementary').textContent).toContain('色散')
  expect(screen.getByRole('region', {name: '模拟对话'}).textContent).toContain('光的折射、可见光谱')
})

test('双面板提供详情和助手标签，切换保留对话', () => {
  render(<App />)
  fireEvent.click(screen.getByText('体验演示宇宙'))
  fireEvent.click(screen.getByRole('button', {name: '光的折射'}))
  fireEvent.click(screen.getByRole('button', {name: '宇宙管理系统'}))
  screen.getByRole('tab', {name: '助手', selected: true})
  fireEvent.click(screen.getByRole('tab', {name: '详情'}))
  screen.getByRole('tab', {name: '详情', selected: true})
  fireEvent.click(screen.getByRole('tab', {name: '助手'}))
  screen.getByText('待机')
})
