import {describe,it,expect} from 'vitest'
import {projectBodies,type SceneBody} from './V2RSceneModel'

const g:SceneBody={id:'g1',name:'计算机系统',kind:'星系',parent:'',x:28,y:46,color:'#88ccff'}
const p:SceneBody={...g,id:'p1',name:'CSAPP',kind:'天体',parent:g.id,celestial:'行星'}
const s:SceneBody={...p,id:'s1',name:'实验',parent:p.id,celestial:'卫星'}
describe('read-only real personal 3D projections',()=>{
  it('empty universe has no seed galaxies or star placeholders',()=>{
    expect(projectBodies([],'').map(a=>a.role)).toEqual(['core'])
  })
  it('shows existing IDs in their hierarchy and exactly one management star per galaxy',()=>{
    const all=[g,p,s];const before=JSON.stringify(all)
    expect(projectBodies(all,'').map(x=>x.id)).toEqual(['',g.id])
    const galaxy=projectBodies(all,g.id)
    expect(galaxy.map(x=>[x.id,x.role])).toEqual([['management-star:g1','management-star'],['p1','planet']])
    expect(projectBodies(all,p.id).map(x=>[x.id,x.role])).toEqual([['p1','planet'],['s1','moon']])
    expect(projectBodies(all,s.id).map(x=>[x.id,x.role])).toEqual([['s1','moon']])
    expect(JSON.stringify(all)).toBe(before)
  })
  it('preserves real placement and identity across rename/reopen/new siblings; views do not import examples',()=>{
    const original=projectBodies([g,p],g.id).find(x=>x.id===p.id)!
    const other={...p,id:'p2',name:'原理'}
    const next=projectBodies(JSON.parse(JSON.stringify([g,other,{...p,name:'重命名'}])),g.id)
    expect(next.find(n=>n.id===p.id)?.xyz).toEqual(original.xyz)
    expect(next.find(n=>n.id===p.id)?.name).toBe('重命名')
    expect(next.find(n=>n.id===other.id)?.xyz).not.toEqual(original.xyz)
    expect(next.some(n=>n.id==='P-ML-01')).toBe(false)
  })
})

