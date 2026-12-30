import {lazy,Suspense,useCallback,useEffect,useRef,useState} from 'react'
import {createPortal} from 'react-dom'
import {GrowthAtlas} from './GrowthAtlas'
import {timeLabel,exactText} from './E7GrowthClient'
import type {E7GrowthEvent} from './E7GrowthPlayback'
import './growth-ceremony.css'
const Assembly=lazy(()=>import('./GrowthCeremony3D'))
const names=['待建地块','施工框架','主体建筑','扩展设施','完成升级']
const fmt=new Intl.NumberFormat('zh-CN',{maximumFractionDigits:2})
export function GrowthCeremony({event:e,label,close,locate,entry='e7'}:{event:E7GrowthEvent;label:string;close:()=>void;locate?:()=>void;entry?:'e5'|'e7'}){
 const dialog=useRef<HTMLDialogElement>(null),[mode,setMode]=useState<'2d'|'3d'>('2d'),[t,setT]=useState(0),[run,setRun]=useState(0)
 const restart=useCallback(()=>setRun(x=>x+1),[])
 const a=e.before,b=e.after,isStage=e.kind==='building-stage'&&typeof a==='number'&&typeof b==='number'&&Number.isInteger(a)&&Number.isInteger(b)&&Math.min(a,b)>=0&&Math.max(a,b)<=4
 const from=isStage?Number(a):0,to=isStage?Number(b):0
 const kind=isStage?(to>from?'build':to<from?'correct':'record'):/revival|review-settled|restored|recovery/.test(e.kind)?'revive':/correct|withdrawn/.test(e.kind)?'correct':'record'
 const act=isStage?(to<from?'建设状态修订':['地块登记','基础施工解锁','主体落成','扩建设施','建筑升级'][to]):label
 useEffect(()=>{const d=dialog.current,focus=document.activeElement as HTMLElement|null;if(d&&typeof d.showModal==='function')d.showModal();else d?.setAttribute('open','');d?.querySelector<HTMLElement>('button')?.focus();return()=>{if(d&&typeof d.close==='function')d.close();focus?.focus()}},[])
 useEffect(()=>{let id=0;const reduced=window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches;if(reduced){setT(1);return}const start=performance.now();const tick=(n:number)=>{const p=Math.max(0,Math.min(1,(n-start)/4800));setT(p);if(p<1)id=requestAnimationFrame(tick)};setT(0);if(typeof requestAnimationFrame==='function')id=requestAnimationFrame(tick);else setT(1);return()=>{if(id)cancelAnimationFrame(id)}},[run,mode])
 const value=(v:unknown)=>typeof v==='number'?fmt.format(v):typeof v==='string'?v:'未记录'
 const numFinal=(v:typeof e.masteryExact)=>{if(!v)return '尚未记录';const n=Number(v.numerator)/Number(v.denominator);return Number.isFinite(n)?fmt.format(n):exactText(v)}
 const num=(v:typeof e.resourceIncome)=>{if(!v)return undefined;const n=Number(v.numerator)/Number(v.denominator);return Number.isFinite(n)?fmt.format(n*t):exactText(v)}
 return createPortal(<dialog ref={dialog} className="cer-dialog" data-testid={entry==='e5'?'e5-stage-replay':'e7-growth-animation'} data-event-id={e.id} aria-label="成长展演" onCancel={x=>{x.preventDefault();close()}} onKeyDown={x=>{if(x.key==='Escape'){x.preventDefault();close()}}}>
 <div className="cer-wrap"><header><small>COGNISPHERE　/　成果档案</small><button type="button" onClick={close}>跳过回放</button></header>
 <main><div className="cer-heading"><small>{timeLabel(e.at)}</small><h2>{act}</h2><p>{typeof e.title==='string'?e.title:label}</p></div>
 {isStage&&<nav aria-label="展演模式"><button aria-pressed={mode==='2d'} onClick={()=>setMode('2d')}>二维展演</button><button aria-pressed={mode==='3d'} onClick={()=>setMode('3d')}>三维装配</button></nav>}
 <div className="cer-plate">{mode==='3d'?<Suspense fallback={<p>载入装配工艺…</p>}><Assembly onReady={restart} fraction={(from+(to-from)*t)/4}/></Suspense>:isStage?<GrowthAtlas from={from} stage={kind==='correct'&&t<.5?from:to} t={t} kind={kind}/>:<svg className="cer-art" viewBox="0 0 640 360" aria-label="事件印记"><g fill="none" stroke={kind==='correct'?'#e5a68d':'#8ed8ce'}>{[38,56,84].map((r,i)=><circle key={r} cx="320" cy="175" r={r} strokeDasharray={i===1?'4 7':undefined} opacity={.4+i*.17}/>)}<path d={kind==='correct'?'M299 174h42':kind==='revive'?'M289 180h15l9-27 12 48 9-22h19':'M299 176l13 13 28-31'} strokeWidth="4"/></g></svg>}</div>
 <small>{mode==='3d'?'研究中心原版装配工艺示意 · 非当前地块实景':isStage?'建筑阶段示意 · 以真实变更记录为准':'本次事件 · 不推算建筑阶段'}</small>
 {isStage&&<p className="cer-step">{kind==='correct'?'按更正凭据重现阶段，不拆除历史成果':t>=.98?'本次建设记录已展示':to===1?'定位地基 · 竖起框架':to===2?'围合墙体 · 加装立面与屋顶':to===3?'连接侧翼 · 扩展设施落位':to===4?'冠部装配 · 点亮塔顶':'测绘地块边界'}</p>}
 <div className="cer-meter" aria-hidden="true"><i style={{width:(100*t)+'%'}}/></div>
 <div className="cer-facts">{isStage&&<span>本次繁荣度变化：无独立记录</span>}{isStage?<strong>{names[from]} <span>→</span> {names[to]} <small>阶段 {from} → {to}</small></strong>:(a!=null||b!=null)&&<strong>{value(a)} → {value(b)}</strong>}
 {e.masteryExact!=null&&<span>核验后掌握度 <b>{numFinal(e.masteryExact)}%</b></span>}
 {e.resourceIncome!=null&&<span>本次资源到账 <b>{num(e.resourceIncome)} 晶元</b></span>}{e.energyIssued!=null&&<span>本次发放能量 <b>{num(e.energyIssued)}</b></span>}
 {e.resourceIncome==null&&e.energyIssued==null&&<span>本事件无关联收益记录</span>}</div>
 <footer><button onClick={()=>setRun(x=>x+1)}>重新播放</button>{locate&&<button onClick={()=>{close();locate()}}>查看实际地块</button>}<button onClick={close}>返回</button><details><summary>事件凭据</summary><p>{e.id}{e.sourceEventId&&' · '+e.sourceEventId}</p>{!!e.receiptIds?.length&&<p>{e.receiptIds.join('、')}</p>}<p>{e.stageRuleVersion!=null&&'建设规则 '+e.stageRuleVersion}{e.ruleVersion!=null&&' · 资源规则 '+e.ruleVersion}{e.sourceId&&' · 源 '+e.sourceId}{e.sourceUnitId&&' · 单元 '+e.sourceUnitId}{e.lineageId&&' · 谱系 '+e.lineageId}{e.lotId&&' · 能量批次 '+e.lotId}</p><p>回放不会再次结算。</p></details></footer>
 </main></div></dialog>,document.body)
}