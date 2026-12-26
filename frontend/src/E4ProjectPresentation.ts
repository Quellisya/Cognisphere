import type {E4Detail,E4Purpose,E4Classification,E4ArtifactKind,E4ArtifactRole,E4Artifact,E4Item} from './E4ProjectClient'
export type VerificationTarget={taskId:string;criterionIndex?:number;knowledgeId?:string}
export type CandidateTarget={projectId:string;itemId:string;title:string;planetId?:string}
export type E4Work=(fn:()=>Promise<E4Detail>,notice?:string)=>Promise<void>
export const e4Message=(e:unknown)=>e instanceof Error?e.message:'未取得实际项目证据回执。'
export const purposeLabel=(p:E4Purpose)=>({material:'学习资料',outcome:'个人学习成果',undecided:'用途待定'})[p]
export const classLabel=(p:E4Classification)=>({historical:'历史成果',new:'新增成果',uncertain:'新旧待确认'})[p]
export const kindLabel=(k:E4ArtifactKind)=>({text:'文字',code:'代码',image:'图片',document:'文档',repository:'项目仓库',exam:'试卷记录',link:'外部链接'})[k]
export const roleLabel=(r:E4ArtifactRole)=>({evidence:'个人证据',background:'团队/场景背景',material:'学习资料',certificate:'证书/课程进度'})[r]
export const readLabel=(r:E4Artifact['readStatus'])=>({readable:'已读取实际内容',unreadable:'不可读 · 待补证','reference-only':'仅保存引用 · 未核验','needs-vision':'图片原件已保存 · 视觉内容未核验'})[r]
export const verifyLabel=(p:E4Item['verification']['status'])=>({pending:'待独立核验',verified:'有效独立核验','not-met':'核验未通过','needs-evidence':'依据失效 / 待补证'})[p]
export const toggle=(list:string[],id:string,checked:boolean)=>checked?[...new Set([...list,id])]:list.filter(x=>x!==id)
export const date=(v?:number|string)=>v===undefined?'时间未记录':typeof v==='number'?new Date(v<1e12?v*1000:v).toLocaleString():v