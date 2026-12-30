import {expect,test} from "vitest"
import {stageVerification,type E1Goal} from "./E1LearningClient"
const g=(status:string)=>({conditions:[{id:"c",knowledgeId:"k",kind:"independent-criterion",operator:"verified"},{id:"other",knowledgeId:"other",kind:"independent-criterion",operator:"verified"}],assessment:{conditions:[{id:"c",status},{id:"other",status:"met"}]}} as unknown as E1Goal)
test("display real evidence, not title, plan completion or another object",()=>{
 const stage={title:"同名",knowledgeId:"k",done:false}
 expect(stageVerification(g("pending"),stage)).toBe("pending")
 expect(stageVerification(g("met"),stage)).toBe("met")
 expect(stage.done).toBe(false)
 expect(stageVerification(g("not-met"),stage)).toBe("not-met")
 expect(stageVerification(g("pending"),{...stage,done:true})).toBe("pending")
 expect(stageVerification(g("met"),{title:"同名",knowledgeId:"wrong"})).toBe("pending")
 expect(stageVerification(g("met"),{title:"未绑定",done:true})).toBe("unbound")
 expect(stageVerification(g("met"),{title:"第二阶段",knowledgeId:"k"})).toBe("met")
})
