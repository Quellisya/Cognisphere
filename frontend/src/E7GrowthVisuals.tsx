import {isExact,metricText,rewardLabels,type E7Exact,type E7SourceSummary,type E7RewardKind} from './E7GrowthClient'

/** Presentation only; round the exact rational, never use this for settlement or qualification. */
export function displayAmount(value:unknown,fallback='待配置或待记录',multiplier=1n):string{
 if(typeof value==='number'&&Number.isSafeInteger(value))return String(BigInt(value)*multiplier)
 if(!isExact(value,true))return fallback
 const signed=BigInt(value.numerator)*multiplier,n=signed<0n?-signed:signed,d=BigInt(value.denominator)
 const rounded=(n*200n+d)/(2n*d)
 if(rounded===0n&&n>0n)return signed<0n?'>−0.01':'<0.01'
 const decimal=String(rounded%100n).padStart(2,'0').replace(/0+$/,'')
 return (signed<0n?'−':'')+String(rounded/100n)+(decimal?'.'+decimal:'')
}
export function exactAudit(value:unknown):string{
 if(isExact(value,true))return String(value.numerator)+'/'+String(value.denominator)
 return metricText(value)
}
function rational(value:unknown):[bigint,bigint]|null{
 if(typeof value==='number'&&Number.isSafeInteger(value)&&value>=0)return [BigInt(value),1n]
 return isExact(value)?[BigInt(value.numerator),BigInt(value.denominator)]:null
}
export function ratioPercent(value:unknown,required:unknown):number|null{
 const a=rational(value),b=rational(required)
 if(!a||!b||b[0]===0n)return null
 const n=a[0]*b[1]*10000n,d=a[1]*b[0]
 return Number(n>=d*10000n?10000n:n/d)/100
}
export function subtractAmounts(value:E7Exact,minimum:E7Exact):E7Exact{
 return {numerator:String(BigInt(value.numerator)*BigInt(minimum.denominator)-BigInt(minimum.numerator)*BigInt(value.denominator)),denominator:String(BigInt(value.denominator)*BigInt(minimum.denominator))}
}
export function GrowthBar({label,value,target,unit='',testId,valueTestId}:{label:string;value:unknown;target?:unknown;unit?:string;testId?:string;valueTestId?:string}){
 const ratio=ratioPercent(value,target===undefined?100:target)
 const amount=displayAmount(value,'待配置或待核验')
 return <div className="e7-chart-row" data-testid={testId}><div className="e7-chart-label"><span>{label}</span><strong data-testid={valueTestId}>{amount}{ratio!==null||isExact(value)||typeof value==='number'?unit:''}{target!==undefined?' / '+displayAmount(target):''}</strong></div>
 {ratio===null?<span className="e7-chart-empty">暂无可计算进度</span>:<progress aria-label={label} value={ratio} max={100}/>}</div>
}
const kinds=Object.keys(rewardLabels) as E7RewardKind[]
export function ContributionBars({summary}:{summary:E7SourceSummary|null|undefined}){
 if(!summary)return <p className="e7-muted">本期贡献尚不可计算。</p>
 const max=Math.max(...kinds.map(k=>summary.byKind[k].count))
 return <div className="e7-contribution-chart" data-testid="e7-contribution-chart"><div className="e7-chart-caption">按真实贡献类型比较（项）</div>{kinds.map(k=><div key={k} className="e7-chart-row"><div className="e7-chart-label"><span>{rewardLabels[k]}</span><strong>{summary.byKind[k].count} 项</strong></div>{max>0?<progress aria-label={rewardLabels[k]} max={max} value={summary.byKind[k].count}/>:null}</div>)}</div>
}
