import {afterEach,expect,test,vi} from 'vitest'
import {act,cleanup,renderHook,waitFor} from '@testing-library/react'
import {useC6Draft,type C6DraftState} from './C6GuideDraft'
import type {C6Conversation} from './C6MemoryClient'
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
const conversation=(recording:'allow'|'exclude',version:number):C6Conversation=>({id:'same-conversation',title:'fixture',recording,version,createdAt:1,updatedAt:1,turnCount:0})
const row=(recording:'allow'|'exclude',version:number,revision:number,prompt='',editId:string|null=null):C6DraftState=>({conversationId:'same-conversation',recording,conversationVersion:version,revision,prompt,editId})
test('R06: delayed old allowed write and ABA sent edit must not persist excluded input or clear a newer identical edit',async()=>{
 const writes:any[]=[];let state=row('allow',1,0),release:((r:Response)=>void)|undefined,delay=false
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  if(input.endsWith('/drafts/activate'))return Response.json({active:true,legacyAvailable:false})
  if(input.includes('/draft?'))return Response.json(state)
  if(input.endsWith('/draft')&&init?.method==='PUT'){
   const b=JSON.parse(String(init.body));writes.push(b)
   if(delay){delay=false;return await new Promise<Response>(r=>{release=r})}
   if(b.conversationVersion!==state.conversationVersion||state.recording!=='allow'||b.expectedRevision!==state.revision)return Response.json({detail:'version'},{status:409})
   state={...state,revision:state.revision+1,prompt:b.prompt,editId:b.editId};return Response.json(state)
  }
  throw Error(input)
 }))
 const {result}=renderHook(()=>useC6Draft('C:/fixture','token',true))
 await act(async()=>{result.current.select(conversation('allow',1))})
 await waitFor(()=>expect(result.current.loaded).toBe(true))
 act(()=>result.current.edit('SAME_TEXT'));await act(async()=>{await result.current.flush()})
 const sent=result.current.capture();expect(sent.editId).toBe(state.editId)
 act(()=>result.current.edit('SECOND_TEXT'));act(()=>result.current.edit('SAME_TEXT'))
 await act(async()=>{await result.current.flush()})
 const newer=result.current.capture();expect(newer.editId).not.toBe(sent.editId);expect(state.prompt).toBe('SAME_TEXT')
 const receipt={...state,revision:state.revision+1};state=receipt
 act(()=>result.current.complete(sent,receipt));expect(result.current.prompt).toBe('SAME_TEXT');expect(result.current.capture().editId).toBe(newer.editId)
 // A prior allowed PUT is delayed. Switch to excluded same ID/version2,
 // type private marker, then resolve stale response; no write may contain it.
 act(()=>result.current.edit('ALLOWED_OLD_PENDING'));delay=true
 let pending:Promise<void>|undefined
 act(()=>{pending=result.current.flush()})
 await waitFor(()=>expect(release).toBeTypeOf('function'))
 const stale={...state,revision:state.revision+1,prompt:'ALLOWED_OLD_PENDING',editId:writes.at(-1).editId}
 state=row('exclude',2,receipt.revision+2)
 act(()=>{result.current.select(conversation('exclude',2));result.current.edit('PRIVATE_EXCLUDED_UNSENT')})
 await act(async()=>{release!(Response.json(stale));await pending})
 await act(async()=>{await result.current.flush()})
 expect(result.current.prompt).toBe('PRIVATE_EXCLUDED_UNSENT')
 expect(writes.some(b=>JSON.stringify(b).includes('PRIVATE_EXCLUDED_UNSENT'))).toBe(false)
 // Back to allow version3 starts a new allowed context, never copying excluded.
 state=row('allow',3,state.revision+1)
 act(()=>result.current.select(conversation('allow',3)));await waitFor(()=>expect(result.current.loaded).toBe(true))
 expect(result.current.prompt).toBe('')
 act(()=>result.current.complete(sent,receipt));expect(result.current.prompt).toBe('')
 expect(writes.every(b=>typeof b.editId==='string'&&[1,3].includes(b.conversationVersion))).toBe(true)
})
