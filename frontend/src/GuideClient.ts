export type GuideMode='skip'|'local'|'online'
export type GuideSettings={directManaged?:boolean;directEnabled?:boolean;directFeeCap?:number|null;mode:GuideMode;model:string;endpoint:string;address:string;configured:boolean;persistent:boolean;revision?:string|number;localModel?:string;onlineModel?:string;legacyAvailable?:boolean;onlineConfigured?:boolean;connection:'untested'|'ok'|'failed';nativeTools:'untested'|'supported'|'unsupported'|'failed'}
export type GuideSuggestion={id:string;text:string;source:string;status:'pending'|'snoozed'|'ignored'}
export type GuideState={revision:string|number;prompt:string;suggestions:GuideSuggestion[]}
export type SettingsRequest={path:string;mode:GuideMode;model?:string;endpoint?:string;address?:string;key?:string;useLegacy?:boolean;clearKey?:boolean;expectedRevision?:number}
export type GuideTest={kind:'connection'|'native-tools';status:'ok'|'failed'|'supported'|'unsupported';message:string}
export class GuideError extends Error{status:number;constructor(status:number,message:string){super(message);this.status=status}}
const root='/api/v2/guide'
async function response<T>(res:Response):Promise<T>{
  if(!res.ok){const data=await res.json().catch(()=>null);const detail=data?.detail;throw new GuideError(res.status,typeof detail==='string'?detail:typeof detail?.message==='string'?detail.message:'操作失败，请检查工作区或服务配置。')}
  return res.json()
}
async function read<T>(name:string,path:string,signal?:AbortSignal){return response<T>(await fetch(root+name+'?'+new URLSearchParams({path}),{cache:'no-store',signal}))}
async function write<T>(name:string,method:'POST'|'PUT'|'PATCH',token:string,body:unknown,signal?:AbortSignal){return response<T>(await fetch(root+name,{method,signal,headers:{'Content-Type':'application/json','X-Session':token},body:JSON.stringify(body)}))}
export const guideSettings=(path:string,signal?:AbortSignal)=>read<GuideSettings>('/settings',path,signal)
export const saveGuideSettings=(token:string,body:SettingsRequest)=>write<GuideSettings>('/settings','PUT',token,body)
export const guideTest=(token:string,path:string,kind:GuideTest['kind'],allowPaid:boolean)=>write<GuideTest>('/test','POST',token,{path,kind,...(allowPaid?{allowPaid:true}:{})})
export const guideState=(path:string,signal?:AbortSignal)=>read<GuideState>('/state',path,signal)
export const guideDraft=(token:string,path:string,prompt:string,expectedRevision:GuideState['revision'])=>write<GuideState>('/draft','PUT',token,{path,prompt,expectedRevision})
export const addSuggestion=(token:string,path:string,text:string,source:string,expectedRevision?:GuideState['revision'])=>write<GuideState>('/suggestions','POST',token,{path,text,source,expectedRevision})
export const setSuggestionStatus=(token:string,path:string,id:string,status:GuideSuggestion['status'],expectedRevision:GuideState['revision'])=>write<GuideState>('/suggestions/'+encodeURIComponent(id),'PATCH',token,{path,status,expectedRevision})
