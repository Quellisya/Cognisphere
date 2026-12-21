import React from 'react'
import {cleanup, fireEvent, render, screen, waitFor} from '@testing-library/react'
import {afterEach, expect, test, vi} from 'vitest'
import {Sharing} from './Sharing'
import type {Body} from './BodyEditor'

afterEach(() => {cleanup();vi.unstubAllGlobals();vi.restoreAllMocks()})
test('large universe defers template controls until opened; reopen starts a fresh selection', {timeout:15000}, async()=>{
  vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:true,json:async()=>({resources:[],routes:[]})}))
  HTMLDialogElement.prototype.showModal=function(){this.open=true}
  HTMLDialogElement.prototype.close=function(){this.open=false;this.dispatchEvent(new Event('close'))}
  const bodies=Array.from({length:1001},(_,i)=>({id:'node-'+i,name:'Node '+i,parent:'',kind:'天体',x:10,y:10,color:'white'}) as Body)
  const {container}=render(<Sharing path="sample" token="sample" bodies={bodies}/>)
  const trigger=screen.getByRole('button',{name:'公开模板'})
  expect(container.querySelectorAll('dialog input')).toHaveLength(0)
  fireEvent.click(trigger)
  const box=await screen.findByLabelText('Node 1000',{exact:true})
  await waitFor(()=>expect((box as HTMLInputElement).disabled||box.matches(':disabled')).toBe(false))
  fireEvent.click(box)
  expect((box as HTMLInputElement).checked).toBe(true)
  fireEvent.click(screen.getByRole('button',{name:'关闭模板'}))
  await waitFor(()=>expect(container.querySelectorAll('dialog input')).toHaveLength(0))
  fireEvent.click(trigger)
  expect((await screen.findByLabelText('Node 1000',{exact:true}) as HTMLInputElement).checked).toBe(false)
})
