import { afterEach, expect, test } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import App from './LegacyApp'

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

test('演示星图中每个节点都有可辨识的天体类型', () => {
  render(<App />)
  fireEvent.click(screen.getByRole('button', { name: '体验演示宇宙' }))
  for (const name of ['光的折射 · 海洋行星', '三棱镜 · 环状气态行星', '可见光谱 · 岩石行星']) {
    expect(screen.getByRole('img', { name })).toBeTruthy()
  }
})

test('纯净模式下按 Escape 恢复选中的天体详情', () => {
  render(<App />)
  const click = (name: string) => fireEvent.click(screen.getByRole('button', { name }))
  click('体验演示宇宙')
  click('三棱镜')
  click('纯净模式')
  expect(screen.getByRole('button', { name: '退出纯净模式' })).toBeTruthy()
  fireEvent.keyDown(window, {key:'Escape'})
  expect(screen.getByRole('heading', { name: '三棱镜' })).toBeTruthy()
  expect(screen.getByRole('button', { name: '纯净模式' })).toBeTruthy()
})

test('低性能模式保留节点定位和详情', () => {
  const page = render(<App />)
  const click = (name: string) => fireEvent.click(screen.getByRole('button', { name }))
  click('体验演示宇宙')
  click('低性能模式')
  expect(page.container.querySelector('canvas')).toBeNull()
  click('可见光谱')
  expect(screen.getByRole('heading', { name: '可见光谱' })).toBeTruthy()
})

test('大型星图限制同时显示的天体数量', () => {
  const bodies = Array.from({length: 1000}, (_, i) => ({
    id:String(i), name:'Fixture '+i, kind:'天体' as const, parent:'', x:0, y:0, color:'#ffffff'
  }))
  const {container} = render(<App session={{workspace:{name:'Test',path:'test'}, token:'t', bodies}}/>)
  expect(container.querySelectorAll('.celestial').length).toBe(200)
  fireEvent.click(screen.getByRole('button',{name:'管理'}))
  fireEvent.change(container.querySelector('input[aria-label="搜索知识"]')!, {target:{value:"Fixture 999"}})
  fireEvent.click(screen.getByText("定位 · Fixture 999"))
  expect(document.activeElement?.id).toBe("body-999")
})

test('English map controls page the sky and editor together', () => {
  const bodies = Array.from({length:201}, (_,i)=>({
    id:String(i), name:'Fixture '+i, kind:'天体' as const, parent:'', x:0, y:0, color:'#ffffff'
  }))
  const {container}=render(<App session={{workspace:{name:'Test',path:'test'},token:'t',bodies}}/>)
  try {
    fireEvent.click(screen.getByRole('button',{name:'管理'}))
    fireEvent.change(screen.getByLabelText(/Interface language/),{target:{value:'en'}})
    fireEvent.click(screen.getByText('Next map page'))
    expect(container.querySelectorAll('.celestial')).toHaveLength(1)
    expect(container.querySelector('.celestial')?.id).toBe('body-200')
    expect((screen.getByLabelText('Edit map') as HTMLSelectElement).options[1].value).toBe('200')
    fireEvent.click(screen.getByText('Previous map page'))
    expect(container.querySelector('.celestial')?.id).toBe('body-0')
  } finally {localStorage.removeItem('interface-language')}
})
test('空白星图从独立入口打开向导，管理功能按需出现', () => {
  render(<App session={{workspace:{name:'初见',path:'fixture'},token:'t'}}/>)
  const button = (name:string) => screen.getByRole('button',{name})
  expect(screen.queryByRole('button',{name:'今日工作台'})).toBeNull()
  fireEvent.click(button('和向导创建第一个星系'))
  expect(button('在线 API')).toBeTruthy()
  fireEvent.click(button('收起向导'))
  fireEvent.click(button('管理'))
  expect(button('今日工作台')).toBeTruthy()
  expect(button('列表')).toBeTruthy()
  expect(button('API 配置')).toBeTruthy()
})
