import {afterEach,expect,test} from 'vitest'
import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import {ReviewRevivalFeedback,reviewRevivalDelta,useReviewRevival} from './E6ReviewFeedback'
import type {NavigationSnapshot,ReviewRevivalEvent} from './V2RNavigationClient'
const event=(eventId:string):ReviewRevivalEvent=>({eventId,directKnowledgeIds:['actual'],projectionPlanetIds:['planet'],neighborKnowledgeIds:['adjacent'],relationId:null})
const nav=(...rows:ReviewRevivalEvent[]):NavigationSnapshot=>({workspaceId:'actual-workspace',revision:rows.length,planets:[],plots:[],links:[],references:[],routes:[],reviewRevivalEvents:rows})
afterEach(cleanup)
test('only new persisted receipt produces feedback; historic or repeated receipt does not',()=>{
 const a=reviewRevivalDelta(undefined,[event('first')]);expect(a.event).toBeUndefined()
 const b=reviewRevivalDelta(a.seen,[event('first'),event('new')]);expect(b.event?.eventId).toBe('new')
 expect(reviewRevivalDelta(b.seen,[event('new')]).event).toBeUndefined()
})
test('actual feedback can be skipped, workspace switch does not replay and removed receipt redacts',()=>{
 function Fixture({scope,data}:{scope:string;data:NavigationSnapshot}){const value=useReviewRevival(scope,data);return value.event?<ReviewRevivalFeedback event={value.event} onDismiss={value.dismiss}/>:null}
 const {rerender}=render(<Fixture scope="one" data={nav(event('old'))}/>)
 expect(screen.queryByTestId('e6-review-revival')).toBeNull()
 rerender(<Fixture scope="one" data={nav(event('old'),event('new'))}/>)
 expect(screen.getByTestId('e6-review-revival').textContent).toContain('相邻响应不改变')
 fireEvent.click(screen.getByRole('button',{name:'跳过回响'}))
 expect(screen.queryByTestId('e6-review-revival')).toBeNull()
 rerender(<Fixture scope="one" data={nav(event('new'),event('next'))}/>)
 expect(screen.getByTestId('e6-review-revival').getAttribute('data-event-id')).toBe('next')
 rerender(<Fixture scope="two" data={nav(event('next'))}/>)
 expect(screen.queryByTestId('e6-review-revival')).toBeNull()
 rerender(<Fixture scope="two" data={nav(event('next'),event('last'))}/>)
 expect(screen.getByTestId('e6-review-revival')).toBeTruthy()
 rerender(<Fixture scope="two" data={nav(event('next'))}/>)
 expect(screen.queryByTestId('e6-review-revival')).toBeNull()
})
