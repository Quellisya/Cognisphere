import {afterEach,expect,test,vi} from 'vitest'
import {e3Request} from './E3EvaluationClient'

const route='/api/v2/learning/evaluation/tasks/owned-id/turn'
const safe='这道题要说明原理或理由。只给数字、选项或简短判断不能证明掌握；请补充依据，再提交。'
const generic='参数或评估证据不符合要求。'
const code='explanation-evidence-required'
afterEach(()=>vi.unstubAllGlobals())
test.each([
 [422,route,'POST','answer',{code,message:'untrusted raw detail'},safe],
 [422,route,'POST','appeal',{code},safe],
 [422,route,'POST','ask',{code},generic],
 [422,route,'GET','answer',{code},generic],
 [422,'/api/v2/exams/other','POST','answer',{code},generic],
 [422,route,'POST','answer',{code:'other',message:'untrusted raw detail'},generic],
 [422,route,'POST','answer','untrusted raw detail',generic],
 [409,route,'POST','answer',{code},'评估对象、草稿版本或授权已变化。请重新读取；未确认的分数不会自动生效。'],
] as const)('renders only the scoped explanation signal (%s %s %s %s %j)',async(status,path,method,action,detail,expected)=>{
 const fetch=vi.fn(async()=>Response.json({detail},{status}))
 vi.stubGlobal('fetch',fetch)
 await expect(e3Request({path:'synthetic',token:'session'},path,method,{action})).rejects.toMatchObject({status,message:expected})
 expect(fetch).toHaveBeenCalledTimes(1)
})
