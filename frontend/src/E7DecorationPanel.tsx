import {useState} from 'react'
import {exactText,previewRedemption,confirmRedemption,placeDecoration,type E7Access,type E7Wallet,type E7CatalogItem,type E7Exact,type E7RedemptionQuote,type E7Asset,type E7KnowledgeGrowth} from './E7GrowthClient'
import './e7-growth.css'
export function E7DecorationPanel({access,wallet,knowledge,onApplied}:{access:E7Access;wallet:E7Wallet;knowledge:E7KnowledgeGrowth[];onApplied:(wallet:E7Wallet)=>void}){
 const [itemId,setItemId]=useState(''),[quantity,setQuantity]=useState('1'),[quote,setQuote]=useState<E7RedemptionQuote>(),[assetId,setAssetId]=useState(''),[targetId,setTargetId]=useState(''),[slot,setSlot]=useState(''),[busy,setBusy]=useState(false),[notice,setNotice]=useState(''),[error,setError]=useState('')
 const item=wallet.catalog.find(x=>x.itemId===itemId),asset=wallet.assets.find(x=>x.id===assetId),target=knowledge.find(k=>k.plotId===targetId),assetLabel=(asset:E7Asset)=>wallet.catalog.find(c=>c.itemId===asset.itemId)?.label??(asset.appearanceKey==='aurora-trim'?'极光装饰线':'星光信标')
 const owned=item?.kind==='style'&&wallet.assets.some(a=>a.itemId===item.itemId&&a.kind==='style')
 const actualQty=item?.kind==='style'?1:Number(quantity),validQty=Number.isInteger(actualQty)&&actualQty>=1&&actualQty<=100
 const slotNumber=slot===''?null:Number(slot),knownSlot=slotNumber!==null&&Number.isInteger(slotNumber)&&slotNumber>=0&&slotNumber<=3
 const occupied=wallet.placements.some(p=>p.targetId===target?.plotId&&p.slot===slotNumber&&p.assetId!==assetId)
 function changed(){setQuote(undefined);setNotice('');setError('')}
 async function work(run:()=>Promise<void>){if(busy)return;setBusy(true);setError('');setNotice('');try{await run()}catch(e){setError(e instanceof Error?e.message:'未取得实际兑换回执。')}finally{setBusy(false)}}
 async function prepare(){if(!item||!validQty||busy||wallet.status!=='ready'||owned)return;await work(async()=>setQuote(await previewRedemption(access,wallet,item,actualQty)))}
 async function redeem(){if(!quote||!quote.canConfirm||quote.revision!==wallet.revision||!item||quote.itemId!==item.itemId)return;await work(async()=>{const result=await confirmRedemption(access,quote);setQuote(undefined);onApplied(result.snapshot);setNotice('已取得兑换回执 '+result.receiptId+'；实际消耗 '+exactText(result.cost)+' 资源。')})}
 async function place(storage=false){if(!asset||busy||storage&&asset.kind!=='entity'||!storage&&!target||!storage&&asset.kind==='entity'&&(!knownSlot||occupied))return;await work(async()=>{const result=await placeDecoration(access,wallet,asset,storage?null:target!.plotId,storage||asset.kind==='style'?null:slotNumber);onApplied(result.snapshot);setNotice((storage?'已收纳':'已应用到真实地块')+' · 免费 · 记录 '+result.receiptId)})}
 return <section className="e7-decoration" data-testid="e7-growth-decoration"><h3>统一资源兑换外观</h3><p className="e7-muted">任何星系的合格学习资源进入同一余额。样式购一次永久复用，实体按件购买、移动和收纳均免费。DP/LDP、正式掌握度和主体建筑等级不可消费。</p>
 <p>实际资源余额 <strong>{exactText(wallet.balance,'规则或余额待配置')}</strong></p>
 {wallet.status!=='ready'?<p>资源规则尚未批准，不能兑换。</p>:wallet.catalog.length===0?<p>当前未批准任何可兑换装饰价格。</p>:<fieldset disabled={busy}><legend>兑换实有装饰</legend>
  <label>选择装饰<select value={itemId} onChange={e=>{setItemId(e.target.value);setQuantity('1');changed()}}><option value="">请选择实际资产</option>{wallet.catalog.map(c=><option key={c.itemId} value={c.itemId}>{c.label} · {c.kind==='style'?'永久样式':'实体'} · {exactText(c.price)} 资源</option>)}</select></label>
  {item?.kind==='entity'&&<label>兑换件数<input type="number" min={1} max={100} value={quantity} onChange={e=>{setQuantity(e.target.value);changed()}}/></label>}
  {owned?<p>该样式已拥有，可直接在不同真实地块复用；不会再扣费。</p>:<button type="button" disabled={!item||!validQty||busy} onClick={()=>void prepare()}>预览兑换</button>}
  {quote&&<div className="e7-preview" data-testid="e7-decoration-quote"><p>实际报价 <strong>{exactText(quote.cost)}</strong> · {quote.quantity} 件 · {quote.kind==='style'?'永久复用':'按件拥有'}</p><p>{quote.canConfirm?'余额足够，尚未扣除任何资源。':'余额不足；未扣除任何资源。'}</p><div className="e7-actions"><button type="button" onClick={()=>setQuote(undefined)}>取消兑换</button><button type="button" className="e7-primary" disabled={!quote.canConfirm||quote.revision!==wallet.revision||busy} onClick={()=>void redeem()}>确认兑换</button></div></div>}
 </fieldset>}
 <details open={wallet.assets.length>0}><summary>已拥有的可用外观 · {wallet.assets.length}</summary>
  {wallet.assets.length?<fieldset disabled={busy}><legend>免费应用、移动与收纳</legend>
   <label>已拥有外观<select value={assetId} onChange={e=>{setAssetId(e.target.value);setTargetId('');setSlot('');changed()}}><option value="">请选择</option>{wallet.assets.map(a=><option key={a.id} value={a.id}>{assetLabel(a)} {a.kind==='style'?'（永久样式）':a.id.slice(0,8)}</option>)}</select></label>
   {asset&&<><label>定位实际知识地块<select value={targetId} onChange={e=>{setTargetId(e.target.value);setSlot('');changed()}}><option value="">请选择真实地块</option>{knowledge.map(k=><option key={k.plotId} value={k.plotId}>{k.title}</option>)}</select></label>
    {asset.kind==='entity'&&<label>附属装饰槽位<select value={slot} onChange={e=>{setSlot(e.target.value);changed()}}><option value="">请选择可用槽位</option>{[0,1,2,3].map(s=><option key={s} value={s} disabled={wallet.placements.some(p=>p.targetId===target?.plotId&&p.slot===s&&p.assetId!==assetId)}>槽位 {s+1}</option>)}</select></label>}
    <div className="e7-actions"><button type="button" disabled={!target||asset.kind==='entity'&&(!knownSlot||occupied)||busy} onClick={()=>void place()}>{asset.kind==='style'?'免费应用样式':'免费放置 / 移动实体'}</button>{asset.kind==='entity'&&<button type="button" disabled={busy||!wallet.placements.some(p=>p.assetId===asset.id&&p.targetId!==null)} onClick={()=>void place(true)}>免费收纳实体</button>}</div>
    <p className="e7-muted">已应用到 {wallet.placements.filter(p=>p.assetId===asset.id&&p.targetId!==null).length} 个地块；不会增加掌握分或新增知识。</p>
   </>}
  </fieldset>:<p>尚未拥有可兑换外观。</p>}
 </details>
 {notice&&<p role="status" data-testid="e7-decoration-receipt">{notice}</p>}{error&&<p role="alert">{error}</p>}
 </section>
}
