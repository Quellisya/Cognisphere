import { afterEach, expect, test, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { Chat } from './Chat'

afterEach(()=>{cleanup(); localStorage.clear(); vi.unstubAllGlobals()})

test.each(['local','online'])('restores the saved %s service without contacting a provider', async mode=>{
  localStorage.setItem('ai-mode',mode)
  localStorage.setItem('ai-model','fixture-model')
  const request=vi.fn(async(url:string)=>new Response(url==='/api/usage'?'""':'[]'))
  vi.stubGlobal('fetch',request)
  render(<Chat token="fixture" locate={()=>{}} />)
  expect(await screen.findByDisplayValue('fixture-model')).toBeTruthy()
  expect(!!screen.queryByLabelText('服务地址')).toBe(mode==='local')
  expect(request.mock.calls.every(args=>['/api/usage','/api/materials'].includes(String(args[0])))).toBe(true)
})

import { Profile } from './Profile'
import { DisplayContext, useDisplay } from './Display'
import { fireEvent } from '@testing-library/react'

test('English profile can hide and restore a commemorative title',()=>{
  localStorage.setItem('interface-language','en')
  function Example(){
    const {t}=useDisplay()
    return <DisplayContext.Provider value={t}><Profile workspacePath="fixture" entries={[
      {id:'1',kind:'E',name:'Fixture',detail:'Fixture',dimensions:[],raw:1,at:'2026-01-01'}
    ]}/></DisplayContext.Provider>
  }
  render(<Example/>)
  screen.getByText('Title · Star map recorder')
  fireEvent.click(screen.getByRole('checkbox',{name:'Hide title'}))
  expect(screen.queryByText('Title · Star map recorder')).toBeNull()
  fireEvent.click(screen.getByRole('checkbox',{name:'Hide title'}))
  screen.getByText('Title · Star map recorder')
})
