/**
 * One explicit UI navigation may request review-question focus. This ticket
 * carries no assessment authority and never chooses a review unit. It can be
 * invalidated by subsequent user input, focus or manual scrolling.
 */
export type ReviewQuestionIntent = {
  readonly cancelled:boolean
  cancel:()=>void
  armViewport:(anchor:HTMLElement)=>void
  beforeOwnedLayout:()=>void
  afterOwnedLayout:(anchor:HTMLElement)=>void
  complete:(heading:HTMLHeadingElement)=>boolean
}
type ScrollStamp={element:HTMLElement;top:number;left:number}
type ViewportStamp={x:number;y:number;elements:ScrollStamp[]}
const MAX_OWNED_LAYOUT_MS=100
const viewportStamp=(anchor:HTMLElement):ViewportStamp=>{
 const win=anchor.ownerDocument.defaultView
 const elements:ScrollStamp[]=[]
 for(let element:HTMLElement|null=anchor;element;element=element.parentElement)
  elements.push({element,top:element.scrollTop,left:element.scrollLeft})
 return {x:win?.scrollX??0,y:win?.scrollY??0,elements}
}
const movedViewport=(stamp:ViewportStamp,win:Window|null)=>
 Math.abs((win?.scrollX??0)-stamp.x)>2||Math.abs((win?.scrollY??0)-stamp.y)>2||
 stamp.elements.some(({element,top,left})=>element.isConnected&&(Math.abs(element.scrollTop-top)>2||Math.abs(element.scrollLeft-left)>2))

/** The question title and first line (not an arbitrarily long full question)
 * should be in the current viewport. Include scrollable ancestor clipping. */
function questionStartVisible(heading:HTMLHeadingElement){
 const win=heading.ownerDocument.defaultView,question=heading.parentElement?.querySelector<HTMLElement>('.e6-question-text')
 if(!win||!question)return false
 const viewport=win.visualViewport
 let top=viewport?.offsetTop??0,bottom=top+(viewport?.height??win.innerHeight)
 for(let node=heading.parentElement;node;node=node.parentElement){
  const overflow=win.getComputedStyle(node).overflowY
  if(node.clientHeight>0&&['auto','scroll','hidden','clip'].includes(overflow)){
   const box=node.getBoundingClientRect()
   top=Math.max(top,box.top+node.clientTop);bottom=Math.min(bottom,box.top+node.clientTop+node.clientHeight)
  }
 }
 const title=heading.getBoundingClientRect(),text=question.getBoundingClientRect()
 const style=win.getComputedStyle(question),font=parseFloat(style.fontSize)||16,line=parseFloat(style.lineHeight)||font*1.5
 return title.height>0&&text.height>0&&title.top>=top+4&&title.bottom<=bottom-4&&text.top>=top+4&&text.top+Math.min(line,text.height)<=bottom-4
}
export function createReviewQuestionIntent(origin:HTMLElement,options:{openingHeading?:()=>HTMLElement|null;deferViewport?:boolean;ownedReviewLayout?:boolean}={}):ReviewQuestionIntent{
 const doc=origin.ownerDocument,win=doc.defaultView
 let ended=false,stamp:ViewportStamp|undefined=options.deferViewport?undefined:viewportStamp(origin),frame:number|undefined
 let layoutPending=false,layoutCommitted=false,layoutFrame:number|undefined,layoutStartedAt=0
 const layoutExpired=()=>performance.now()-layoutStartedAt>MAX_OWNED_LAYOUT_MS
 const allowed=(target:EventTarget|null)=>target===origin||target===doc.body||target===doc.documentElement||target===null||target===options.openingHeading?.()
 function cancel(){
  if(ended)return
  ended=true
  for(const name of ['pointerdown','mousedown','touchstart','touchmove','wheel','keydown'])doc.removeEventListener(name,interrupt,true)
  doc.removeEventListener('focusin',focusChanged,true)
  if(frame!==undefined)win?.cancelAnimationFrame?.(frame)
  if(layoutFrame!==undefined)win?.cancelAnimationFrame?.(layoutFrame)
 }
 function interrupt(){cancel()}
 function armViewport(anchor:HTMLElement){if(!ended&&!stamp&&anchor.ownerDocument===doc)stamp=viewportStamp(anchor)}
 // Only the explicit score/skip journey may declare its own synchronous
 // DOM changes. Every stable interval still uses the original scroll guard;
 // all input/focus interruption listeners stay armed throughout each commit.
 function beforeOwnedLayout(){
  if(ended||!options.ownedReviewLayout)return
  if(layoutPending?layoutExpired():!!stamp&&movedViewport(stamp,win)){cancel();return}
  if(!layoutPending)layoutStartedAt=performance.now()
  if(layoutFrame!==undefined){win?.cancelAnimationFrame?.(layoutFrame);layoutFrame=undefined}
  layoutPending=true;layoutCommitted=false
 }
 function afterOwnedLayout(anchor:HTMLElement){
  if(ended||!options.ownedReviewLayout||!layoutPending||layoutCommitted||!anchor.isConnected||anchor.ownerDocument!==doc)return
  if(layoutExpired()){cancel();return}
  layoutCommitted=true
  // Sample once after the actual render, including native scroll anchoring.
  // The focused old button may have been replaced by the new actual cycle.
  const settle=()=>{
   layoutFrame=undefined
   if(ended)return
   if(layoutExpired()){cancel();return}
   const actual=origin.isConnected?origin:anchor
   if(!actual.isConnected){cancel();return}
   stamp=viewportStamp(actual);layoutPending=false;layoutCommitted=false
  }
  if(win&&typeof win.requestAnimationFrame==='function')layoutFrame=win.requestAnimationFrame(settle)
  else settle()
 }
 function focusChanged(event:FocusEvent){
  if(!allowed(event.target)){cancel();return}
  const heading=options.openingHeading?.()
  // Opening the targeted review may deliberately focus its panel heading.
  // Capture scrolling only after that existing one-time opener focus settles.
  if(options.deferViewport&&!stamp&&heading&&event.target===heading&&win){
   if(frame!==undefined)win.cancelAnimationFrame?.(frame)
   if(typeof win.requestAnimationFrame==='function')frame=win.requestAnimationFrame(()=>{frame=undefined;armViewport(heading)})
   else armViewport(heading)
  }
 }
 for(const name of ['pointerdown','mousedown','touchstart','touchmove','wheel','keydown'])doc.addEventListener(name,interrupt,{capture:true,passive:true})
 doc.addEventListener('focusin',focusChanged,true)
 return {
  get cancelled(){return ended},
  cancel,armViewport,beforeOwnedLayout,afterOwnedLayout,
  complete(heading){
   if(ended||!heading.isConnected||heading.ownerDocument!==doc||heading.closest('[hidden],[inert],[aria-hidden="true"]')||!allowed(doc.activeElement)||(stamp&&!(layoutPending&&layoutCommitted&&!layoutExpired())&&movedViewport(stamp,win))){cancel();return false}
   if(win)for(let node:HTMLElement|null=heading;node;node=node.parentElement){const style=win.getComputedStyle(node);if(style.display==='none'||style.visibility==='hidden'){cancel();return false}}
   // Remove listeners BEFORE our own focus/scroll. Never focus a textarea.
   cancel()
   try{
    heading.focus({preventScroll:true})
    if(doc.activeElement!==heading)return false
    if(!questionStartVisible(heading)&&typeof heading.scrollIntoView==='function')
     heading.scrollIntoView({block:'start',inline:'nearest',behavior:'auto'})
    return true
   }catch{return false}
  }
 }
}
