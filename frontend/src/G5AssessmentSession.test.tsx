import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import {G5AssessmentSession} from './G5AssessmentSession'
import type {GuideSettings} from './GuideClient'
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
test('explicitly selects fixed scope, confirms sole assessment capability, and validates reusable marker',async()=>{
 const calls:any[]=[],created=vi.fn(),profile:GuideSettings={mode:'local',model:'m1',configured:true,persistent:true,revision:1,connection:'ok',nativeTools:'supported',endpoint:'http://localhost/v1',address:'http://localhost/v1'}
 vi.stubGlobal('fetch',vi.fn(async(url:string,init:RequestInit)=>{const body=JSON.parse(String(init.body));calls.push([url,body]);if(url.endsWith('/scopes'))return Response.json({id:'s1',parentId:null,model:'m1',galaxyIds:['g1'],noteIds:[]});return Response.json({id:'gr1',version:1,state:'active',profileRevision:1,expiresAt:1999999999,remaining:{calls:12,inputChars:100000,outputTokens:24000,feeCents:null},scopeId:'s1',purpose:'task',capabilities:['learning-eval'],assessmentReuse:'scoped-session',limits:{maxCalls:12,maxInputChars:100000,maxOutputTokens:24000,maxFeeCents:null,ttlSeconds:3600}})}))
 render(<G5AssessmentSession path="synthetic" token="token" profile={profile} galaxies={[{id:'g1',name:'计算机系统'}]} onCreated={created}/>)
 fireEvent.click(screen.getByText('学习评估会话授权'));const button=screen.getByRole<HTMLButtonElement>('button',{name:'建立评估会话授权'});expect(button.disabled).toBe(true)
 fireEvent.click(screen.getByLabelText('计算机系统'));expect(button.disabled).toBe(true);expect(calls).toHaveLength(0)
 fireEvent.click(screen.getByLabelText(/我确认仅在上述/));fireEvent.click(button)
 await screen.findByText(/已取得评估会话授权回执/);await waitFor(()=>expect(calls).toHaveLength(2));expect(calls[0][1]).toMatchObject({galaxyIds:['g1'],noteIds:[]});expect(calls[1][1]).toMatchObject({scopeId:'s1',purpose:'task',capabilities:['learning-eval'],assessmentReuse:'scoped-session',allowPaid:false})
})