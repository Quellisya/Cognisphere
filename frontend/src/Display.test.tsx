import {Tasks} from './Tasks'
import {expect,test,vi} from 'vitest'
import {render,fireEvent,screen,cleanup} from '@testing-library/react'
import {DisplayContext,useDisplay} from './Display'
import {Planner} from './Planner'

import {Verification} from './Verification'

function Workspace({check=false}={}){
  const {panel,t}=useDisplay()
  return <DisplayContext.Provider value={t}>{panel}{check?<Verification id="1" token="test" criteria={[{dimension:"计算",standard:"准确"}]}/>:<Planner token="test"/>}</DisplayContext.Provider>
}

test('switching interface language updates the planner in place',()=>{
  vi.stubGlobal('fetch',()=>new Promise(()=>{}))
  try {
    render(<Workspace/>)
    const launcher=screen.getByRole('button',{name:'今日工作台'})
    fireEvent.change(screen.getByLabelText(/Interface language/),{target:{value:'en'}})
    expect(launcher.textContent).toBe("Today's dashboard")
  } finally {
    cleanup()
    localStorage.removeItem('interface-language')
    vi.unstubAllGlobals()
  }
})

test('switching language keeps the answer and selected mode', async()=>{
  vi.stubGlobal('fetch',async()=>({json:async()=>({history:[],count:1,limit:3,current:{index:0,question:'计算'}})}))
  try {
    render(<Workspace check/>)
    const mode=await screen.findByRole('combobox') as HTMLSelectElement
    fireEvent.change(mode,{target:{value:'开卷'}})
    fireEvent.change(screen.getByRole('textbox'),{target:{value:'今日工作台'}})
    fireEvent.change(screen.getByLabelText(/Interface language/),{target:{value:'en'}})
    expect(mode.selectedOptions[0].textContent).toBe('Open book')
    expect(mode.value).toBe('开卷')
    expect((screen.getByLabelText('Your answer') as HTMLTextAreaElement).value).toBe('今日工作台')
  } finally {
    cleanup()
    localStorage.removeItem('interface-language')
    vi.unstubAllGlobals()
  }
})

test('English task draft preserves the source text and difficulty value',()=>{
  function Draft(){
    const {panel,t}=useDisplay()
    return <DisplayContext.Provider value={t}>{panel}<Tasks workspacePath="language" token="test" logs={[]} bodies={[]}/></DisplayContext.Provider>
  }
  try {
    render(<Draft/>)
    fireEvent.change(screen.getByLabelText('成果原文'),{target:{value:'理解'}})
    fireEvent.change(screen.getByLabelText(/Interface language/),{target:{value:'en'}})
    expect((screen.getByLabelText('Original work') as HTMLTextAreaElement).value).toBe('理解')
    const difficulty=screen.getByLabelText('Difficulty') as HTMLSelectElement
    expect(difficulty.value).toBe('普通知识学习')
    expect(difficulty.selectedOptions[0].textContent).toBe('Standard learning')
  } finally {
    cleanup()
    localStorage.removeItem('interface-language')
    sessionStorage.removeItem('task-draft:v1:language')
  }
})
