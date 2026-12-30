export type Analogy = {source:string, target:string, shared:string, difference:string, limit:string}

export function parseAnalogy(source:string, reply:string): Analogy {
  const {target, shared, difference, limit} = JSON.parse(reply)
  if (![target,shared,difference,limit].every(s => typeof s === 'string' && s.trim() && s.length <= 500)
      || target.trim() === source || target.length > 80) throw Error()
  return {source, target:target.trim(), shared, difference, limit}
}

export function Comparison({route}: {route:Analogy}) {
  return <article>
    <strong>{route.source} ↔ {route.target}</strong>
    <p>类比不等价 · 共同机制：{route.shared}</p>
    <p>差异：{route.difference}</p>
    <p>失效条件：{route.limit}</p>
  </article>
}
