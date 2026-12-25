import { expect, test } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import App from './LegacyApp'

test('切换天体同步刷新详情，Esc 返回最近选中的天体', () => {
  render(<App />)
  fireEvent.click(screen.getByText('体验演示宇宙'))
  fireEvent.click(screen.getByRole('button', { name: '光的折射' }))
  const panel = screen.getByRole('complementary')
  expect(panel.textContent).toMatch(/概览.*传播方向.*关联.*三棱镜.*资源.*光路图.*证据.*折射角/)
  const prism = screen.getByRole('button', { name: '三棱镜' })
  fireEvent.click(prism)
  expect(panel.textContent).toMatch(/概览.*色散.*关联.*可见光谱.*资源.*实验步骤.*证据.*观察记录/)
  expect(panel.textContent).not.toContain('折射角')
  screen.getByRole('button', { name: '关闭详情' }).focus()
  fireEvent.keyDown(document.activeElement!, { key: 'Escape' })
  expect(screen.queryByRole('complementary')).toBeNull()
  expect(document.activeElement).toBe(prism)
})
