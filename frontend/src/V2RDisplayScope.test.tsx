import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import {afterEach,expect,test} from 'vitest'
import {useDisplay} from './Display'
function Harness({scope}:{scope:string}){const {panel}=useDisplay(scope);return <>{panel}</>}
afterEach(()=>{cleanup();localStorage.clear()})
test('same workspace remembers accessibility preferences; independently restored instance on reused path with same manifest ID starts default',()=>{
 const one=JSON.stringify(['C:/original','same-manifest','old-profile']),two=JSON.stringify(['C:/original','same-manifest','restored-profile'])
 const view=render(<Harness scope={one}/>);fireEvent.click(screen.getByRole('button',{name:'显示偏好 / Display'}))
 fireEvent.click(screen.getByLabelText('减少动态 / Reduce motion'));fireEvent.click(screen.getByLabelText('降低透明度 / Reduce transparency'))
 expect(document.documentElement.dataset.cgLowTransparency).toBe('true');expect(document.documentElement.dataset.cgReducedMotion).toBe('true')
 view.rerender(<Harness scope={two}/>);expect((screen.getByLabelText('降低透明度 / Reduce transparency') as HTMLInputElement).checked).toBe(false)
 expect(document.documentElement.dataset.cgLowTransparency).toBe('false')
 view.rerender(<Harness scope={one}/>);expect((screen.getByLabelText('降低透明度 / Reduce transparency') as HTMLInputElement).checked).toBe(true)
 expect(document.documentElement.dataset.cgReducedMotion).toBe('true')
})
