// @vitest-environment jsdom
import {describe,it,expect,vi,afterEach} from 'vitest'
import {render,screen,fireEvent,cleanup} from '@testing-library/react'
import {V2RNoteReader,parseReaderMarkdown,readChart} from './V2RNoteReader'
afterEach(cleanup)
const original=[
 '# 高速缓存',
 '读 $S=2^s$；引用 [局部性](note:k2)。',
 '$$\\frac{a}{b}$$',
 '| 组 | 次数 |','| --- | --- |','| A | 32 |',
 '```c','int a = 1;','<script>alert(1)</script>','```',
 '```chart','label,value','命中,12','损失,-4','```',
 '![远程图片](https://external.invalid/image.png)',
 '<img src=x onerror=alert(1)>',
].join('\n')
describe('C2 actual note reader',()=>{
 it('renders safe authored math, table, code, chart and stable local references; raw exact',()=>{
  const follow=vi.fn(),attachment=vi.fn()
  const r=render(<V2RNoteReader note={{id:'n1',body:original,source:'课内笔记'}} onReference={follow}
   attachments={[{id:'a1',source:'图解.pdf',size:1024,mediaType:'application/pdf',href:'/api/v2/library/note/n1/attachment/a1'}]} onAttachment={attachment}
   privacy={{strict:true,agentReadable:false,shareEligible:false}}/>)
  expect(r.container.querySelectorAll('.katex').length).toBe(2)
  expect(r.container.querySelector('table')).not.toBeNull()
  expect(r.container.querySelector('[data-reader-chart]')).not.toBeNull()
  expect(r.container.querySelector('[data-reader-code=c]')?.textContent).toContain('int a = 1;')
  expect(r.container.querySelector('script')).toBeNull()
  expect(r.container.querySelector('img')).toBeNull()
  expect(screen.getByText('严格本地')).toBeTruthy()
  fireEvent.click(r.container.querySelector('[data-reader-reference="k2"]')!)
  expect(follow).toHaveBeenCalledWith('k2')
  fireEvent.click(screen.getByRole('button',{name:'打开附件'}))
  expect(attachment).toHaveBeenCalledWith(expect.objectContaining({id:'a1'}))
  fireEvent.click(screen.getByRole('button',{name:'查看原文'}))
  expect(r.container.querySelector('[data-note-markdown-original]')?.textContent).toBe(original)
 })
 it('AI provenance distinct and disabled missing known ref; no arbitrary remote DOM or execution',()=>{
  const r=render(<V2RNoteReader note={{id:'ai-1',body:'[坏链](note:k2) [远程](https://example.invalid) <iframe src="https://x.invalid"></iframe>',source:'向导回复',metadata:{kind:'ai',origin:'guide-reply'}}}
   references={[{noteId:'k2',title:'坏链',missing:true}]} onReference={vi.fn()}/>)
  expect(r.container.querySelector('[data-note-kind]')?.getAttribute('data-note-kind')).toBe('ai')
  expect(screen.getByText('AI 笔记')).toBeTruthy()
  expect((r.container.querySelector('[data-reader-reference=k2]') as HTMLButtonElement).disabled).toBe(true)
  expect(r.container.querySelector('iframe')).toBeNull()
  expect(r.container.querySelector('[href="https://example.invalid"]')).toBeNull()
 })
 it('chart parser declines arbitrary code and preserves malformed source through fallback',()=>{
  expect(readChart('window.alert(1)')).toBeUndefined()
  expect(readChart('label,value\na,Infinity')).toBeUndefined()
  expect(readChart('[{"label":"a","value":-5}]')).toEqual([{label:'a',value:-5}])
  expect(parseReaderMarkdown('```js\n$x$\n```')).toEqual([{kind:'fence',body:'$x$',language:'js'}])
 })
})


describe('C2 J12 exact original search match',()=>{
 it('uses original Unicode codepoint offsets, preserves byte-equivalent raw text, rejects invalid range',()=>{
  const body='🌌甲 高速缓存\n第二段'
  const r=render(<V2RNoteReader note={{id:'n',source:'原文',body,expected_version:'v1'}} match={{offset:3,length:4}}/>)
  const raw=r.container.querySelector('[data-note-markdown-original]')!
  expect(raw.textContent).toBe(body)
  const mark=r.container.querySelector('mark[data-note-match-offset="3"]')!
  expect(mark.textContent).toBe('高速缓存')
  r.unmount()
  const other=render(<V2RNoteReader note={{id:'n',source:'原文',body}} match={{offset:999,length:4}}/>)
  expect(other.container.querySelector('[data-note-match-offset]')).toBeNull()
  expect(other.container.querySelector('[data-note-markdown-original]')).toBeNull()
 })
})

describe('C2 technical Markdown identifiers',()=>{
 it('preserves intraword underscores in actual identifier, independent emphasis still rendered',()=>{
  const sentinel='C2_SYNTHETIC_NOT_AUTHORIZED_TAIL_A'
  const body=sentinel+' _斜体_ __加粗__ '+ '的_标识_符 '+ '`'+sentinel+'`'+'\n\n```c\n'+sentinel+'\n```'
  const r=render(<V2RNoteReader note={{source:'技术笔记',body}}/>)
  expect(r.container.querySelector('.v2r-reader-article p')?.textContent).toContain(sentinel)
  expect(r.container.querySelector('.v2r-reader-article p')?.textContent).toContain('的_标识_符')
  expect([...r.container.querySelectorAll('em')].map(n=>n.textContent)).toEqual(['斜体'])
  expect([...r.container.querySelectorAll('strong')].map(n=>n.textContent)).toEqual(['加粗'])
  expect(r.container.querySelector('pre code')?.textContent).toBe(sentinel)
  fireEvent.click(screen.getByRole('button',{name:'查看原文'}))
  expect(r.container.querySelector('[data-note-markdown-original]')?.textContent).toBe(body)
 })
})

describe('C2 long fenced code block local viewport',()=>{
 it('preserves all 600+ characters and whitespace with keyboard-scrollable pre',()=>{
  const code='    '+ 'int very_long_identifier_'.repeat(32)+';\n  return 0;'
  const body='普通正文\n\n```c\n'+code+'\n```'
  const r=render(<V2RNoteReader note={{source:'代码',body}}/>)
  const pre=r.container.querySelector('.v2r-reader-code>pre')!
  expect(pre.getAttribute('tabindex')).toBe('0')
  expect(pre.querySelector('code')?.textContent).toBe(code)
  expect(r.container.querySelector('.v2r-reader-article p')?.textContent).toBe('普通正文')
  fireEvent.click(screen.getByRole('button',{name:'查看原文'}))
  expect(r.container.querySelector('[data-note-markdown-original]')?.textContent).toBe(body)
 })
})
