import {afterEach,beforeEach,expect,test,vi} from 'vitest'
import {createReviewQuestionIntent} from './ReviewQuestionFocus'

const oldScroll=Object.getOwnPropertyDescriptor(HTMLElement.prototype,'scrollIntoView')
let scroll=vi.fn()
function fixture(){
 const container=document.createElement('section')
 container.innerHTML='<button id="start">Start</button><button id="other">Other</button><div class="e6-question"><h3 tabindex="-1">Question</h3><p class="e6-question-text">Actual question</p><textarea></textarea></div>'
 document.body.append(container)
 const start=container.querySelector<HTMLButtonElement>('#start')!,other=container.querySelector<HTMLButtonElement>('#other')!,heading=container.querySelector<HTMLHeadingElement>('h3')!,question=container.querySelector<HTMLElement>('.e6-question-text')!
 start.focus()
 return {container,start,other,heading,question,answer:container.querySelector('textarea')!}
}
beforeEach(()=>{scroll=vi.fn();Object.defineProperty(HTMLElement.prototype,'scrollIntoView',{configurable:true,writable:true,value:scroll})})
afterEach(()=>{document.body.replaceChildren();if(oldScroll)Object.defineProperty(HTMLElement.prototype,'scrollIntoView',oldScroll);else Reflect.deleteProperty(HTMLElement.prototype,'scrollIntoView');delete document.documentElement.dataset.cgReducedMotion})

test('explicit intent focuses heading without input or smooth movement, consumes only once',()=>{
 const {start,heading,answer}=fixture();document.documentElement.dataset.cgReducedMotion='true'
 const request=createReviewQuestionIntent(start)
 expect(request.complete(heading)).toBe(true)
 expect(document.activeElement).toBe(heading);expect(document.activeElement).not.toBe(answer)
 expect(scroll).toHaveBeenCalledTimes(1);expect(scroll).toHaveBeenCalledWith({block:'start',inline:'nearest',behavior:'auto'})
 expect(request.complete(heading)).toBe(false);expect(scroll).toHaveBeenCalledTimes(1)
})
test.each(['pointerdown','mousedown','wheel','touchstart','touchmove','keydown'])('subsequent manual %s cancels navigation',name=>{
 const {start,heading}=fixture(),request=createReviewQuestionIntent(start)
 document.dispatchEvent(new Event(name,{bubbles:true}))
 expect(request.cancelled).toBe(true);expect(request.complete(heading)).toBe(false);expect(scroll).not.toHaveBeenCalled()
 expect(document.activeElement).toBe(start)
})
test('user moves focus or scrolls via a scrollbar without a wheel event',()=>{
 const {container,start,other,heading}=fixture()
 const a=createReviewQuestionIntent(start);other.focus()
 expect(a.complete(heading)).toBe(false);expect(document.activeElement).toBe(other)
 start.focus();const b=createReviewQuestionIntent(start);container.scrollTop=80
 expect(b.complete(heading)).toBe(false);expect(scroll).not.toHaveBeenCalled()
})
test('targeted workbench opener permits its expected panel heading then the actual question, but not other focus',()=>{
 const {start,other,heading}=fixture(),panelTitle=document.createElement('h2')
 panelTitle.tabIndex=-1;document.body.append(panelTitle)
 const a=createReviewQuestionIntent(start,{openingHeading:()=>panelTitle,deferViewport:true})
 panelTitle.focus();a.armViewport(panelTitle)
 expect(a.complete(heading)).toBe(true);expect(document.activeElement).toBe(heading)
 start.focus();const b=createReviewQuestionIntent(start,{openingHeading:()=>panelTitle,deferViewport:true})
 panelTitle.focus();other.focus()
 expect(b.complete(heading)).toBe(false);expect(document.activeElement).toBe(other)
})
test('already-visible heading and first line of a very long question need no scrolling',()=>{
 const {start,heading,question}=fixture()
 vi.spyOn(heading,'getBoundingClientRect').mockReturnValue(new DOMRect(10,100,200,20))
 vi.spyOn(question,'getBoundingClientRect').mockReturnValue(new DOMRect(10,140,200,2000))
 const a=createReviewQuestionIntent(start)
 expect(a.complete(heading)).toBe(true);expect(document.activeElement).toBe(heading);expect(scroll).not.toHaveBeenCalled()
 vi.restoreAllMocks()
})
test('hidden or detached question is never focused; no input interception',()=>{
 const a=fixture(),request=createReviewQuestionIntent(a.start);a.container.hidden=true
 expect(request.complete(a.heading)).toBe(false);a.container.remove()
 const b=fixture(),detached=createReviewQuestionIntent(b.start);b.heading.remove()
 expect(detached.complete(b.heading)).toBe(false);expect(scroll).not.toHaveBeenCalled()
})

function controlledFrames(){
 let id=0;const callbacks=new Map<number,FrameRequestCallback>()
 const request=vi.spyOn(window,'requestAnimationFrame').mockImplementation(cb=>{callbacks.set(++id,cb);return id})
 const cancel=vi.spyOn(window,'cancelAnimationFrame').mockImplementation(i=>{callbacks.delete(i)})
 return {callbacks,flush:()=>{const ready=[...callbacks.values()];callbacks.clear();for(const cb of ready)cb(performance.now())},restore:()=>{request.mockRestore();cancel.mockRestore()}}
}
test('submit-owned layout permits the observed 1088→1034→1290 native reflow and next committed render once',()=>{
 const {container,start,heading}=fixture(),f=controlledFrames()
 try{
  container.scrollTop=1088;const ticket=createReviewQuestionIntent(start,{ownedReviewLayout:true})
  ticket.beforeOwnedLayout();ticket.afterOwnedLayout(container);container.scrollTop=1034;f.flush()
  expect(ticket.cancelled).toBe(false)
  ticket.beforeOwnedLayout();start.remove();ticket.afterOwnedLayout(heading);container.scrollTop=1290;f.flush()
  expect(ticket.cancelled).toBe(false)
  ticket.beforeOwnedLayout();container.scrollTop=1300;ticket.afterOwnedLayout(heading)
  expect(ticket.complete(heading)).toBe(true);expect(document.activeElement).toBe(heading)
  expect(scroll).toHaveBeenCalledTimes(1);expect(ticket.complete(heading)).toBe(false)
  expect(f.callbacks.size).toBe(0)
 }finally{f.restore()}
})
test('stable network wait still rejects raw manual viewport movement without an input event',()=>{
 const {container,start,heading}=fixture(),f=controlledFrames()
 try{
  const ticket=createReviewQuestionIntent(start,{ownedReviewLayout:true})
  ticket.beforeOwnedLayout();ticket.afterOwnedLayout(container);container.scrollTop=12;f.flush()
  container.scrollTop=120;ticket.beforeOwnedLayout()
  expect(ticket.cancelled).toBe(true);expect(ticket.complete(heading)).toBe(false);expect(scroll).not.toHaveBeenCalled()
 }finally{f.restore()}
})
test('manual wheel and changed focus interrupt even within an owned commit',()=>{
 const {container,start,heading,other}=fixture(),f=controlledFrames()
 try{
  const ticket=createReviewQuestionIntent(start,{ownedReviewLayout:true})
  ticket.beforeOwnedLayout();ticket.afterOwnedLayout(container)
  document.dispatchEvent(new Event('wheel',{bubbles:true}))
  expect(ticket.cancelled).toBe(true);expect(ticket.complete(heading)).toBe(false)
  start.focus();const second=createReviewQuestionIntent(start,{ownedReviewLayout:true})
  second.beforeOwnedLayout();second.afterOwnedLayout(container);other.focus()
  expect(second.cancelled).toBe(true);expect(second.complete(heading)).toBe(false);expect(f.callbacks.size).toBe(0)
  expect(scroll).not.toHaveBeenCalled()
 }finally{f.restore()}
})
test('original ticket cannot opt into an owned layout and an uncommitted or expired phase cannot mask movement',()=>{
 const {container,start,heading}=fixture(),f=controlledFrames()
 try{
  const ordinary=createReviewQuestionIntent(start)
  ordinary.beforeOwnedLayout();ordinary.afterOwnedLayout(container);container.scrollTop=10
  expect(ordinary.complete(heading)).toBe(false)
  const uncommitted=createReviewQuestionIntent(start,{ownedReviewLayout:true})
  uncommitted.beforeOwnedLayout();container.scrollTop=20
  expect(uncommitted.complete(heading)).toBe(false)
  const now=vi.spyOn(performance,'now').mockReturnValue(100)
  try{
   const expired=createReviewQuestionIntent(start,{ownedReviewLayout:true})
   expired.beforeOwnedLayout();expired.afterOwnedLayout(container);container.scrollTop=30
   now.mockReturnValue(250);f.flush()
   expect(expired.cancelled).toBe(true);expect(expired.complete(heading)).toBe(false)
  }finally{now.mockRestore()}
  expect(scroll).not.toHaveBeenCalled()
 }finally{f.restore()}
})
