import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import {G4GrantSummary} from './G4GrantSummary'
import {g3KnowledgeMapIntent} from './G3KnowledgeMapIntent'
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
test('declared actions are suggested, questions and negations stay in chat',()=>{for(const s of ['从高速缓存向未知知识拓展','拓展 CSAPP 知识'])expect(g3KnowledgeMapIntent(s)).toBe('generate');for(const s of ['不要从高速缓存向未知知识拓展','如何拓展 CSAPP 知识','可以帮我拓展 CSAPP 知识？'])expect(g3KnowledgeMapIntent(s)).toBe('none')})
test('workspace read-only on open, confirmed revoke uses displayed version, refresh reads server state',async()=>{
 let state='active';const calls:any[]=[],done=vi.fn()
 vi.stubGlobal('fetch',vi.fn(async(url:string,init:RequestInit)=>{const body=JSON.parse(String(init.body));calls.push([url,body]);expect(body.path).toBe('E:/synthetic');if(url.endsWith('/revoke')){state='revoked';return Response.json({id:'synthetic',state})}
 return Response.json({grants:[{id:'synthetic',state,version:3,expiresAt:1999999999,purpose:'conversation',remaining:{calls:4,outputTokens:200,feeCents:null}}],scopes:[],materialGrantCounts:{active:0,expired:0,scopeChanged:0}})}))
 render(<G4GrantSummary path="E:/synthetic" token="synthetic-session" onRevoked={done}/>)
 await screen.findByText(/有效调用授权 1 项/);expect(calls).toHaveLength(1)
 fireEvent.click(screen.getByText('查看范围、到期与撤销'));fireEvent.click(screen.getByText('停止此授权'));expect(calls).toHaveLength(1)
 fireEvent.click(screen.getByText('确认停止'));await waitFor(()=>expect(done).toHaveBeenCalledWith('grant','synthetic'));await screen.findByText(/有效调用授权 0 项/);expect(calls[1]).toEqual(['/api/v2/agent/grants/synthetic/revoke',{path:'E:/synthetic',version:3}])
})
test('bad server response is unavailable, not an empty or active grant',async()=>{vi.stubGlobal('fetch',vi.fn(async()=>Response.json({})));render(<G4GrantSummary path="isolated" token="x" onRevoked={()=>{}}/>);await screen.findByRole('alert');expect(screen.queryByText(/有效调用授权 0 项/)).toBeNull()})