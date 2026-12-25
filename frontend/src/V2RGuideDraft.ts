import {useCallback,useEffect,useRef,useState} from 'react'
import {GuideError,guideDraft,guideState,type GuideState} from './GuideClient'
/** CAS-backed workspace draft. Never persist a provider key or overwrite another editor. */
export function useGuideDraft(path:string|undefined,token:string,enabled:boolean){
  const [prompt,setPrompt]=useState(''),[status,report]=useState(''),[loaded,ready]=useState(!enabled)
  const revision=useRef<GuideState['revision']|undefined>(undefined),saved=useRef(''),latest=useRef(''),dirty=useRef(false)
  const inFlight=useRef(false),alive=useRef(true),conflict=useRef(false)
  const pathRef=useRef(path);pathRef.current=path
  const retry=useRef(false)
  useEffect(()=>{alive.current=true;return()=>{alive.current=false}},[])
  function edit(value:string){latest.current=value;dirty.current=true;setPrompt(value)}
  useEffect(()=>{
    if(!enabled||!path)return
    const controller=new AbortController();ready(false);report('正在恢复草稿…')
    guideState(path,controller.signal).then(state=>{if(controller.signal.aborted)return;revision.current=state.revision;saved.current=state.prompt
      if(!dirty.current){latest.current=state.prompt;setPrompt(state.prompt)}ready(true);report('草稿已恢复')})
      .catch(()=>{if(!controller.signal.aborted){ready(true);report('草稿读取失败，当前输入仍保留。')}})
    return()=>controller.abort()
  },[path,enabled])
  const flush=useCallback(async(force=false)=>{
    if(!enabled||!path||inFlight.current||(!force&&conflict.current))return
    if(latest.current===saved.current&&revision.current!==undefined)return
    inFlight.current=true;report('正在保存草稿…')
    try{
      if(revision.current===undefined||force){const state=await guideState(path);revision.current=state.revision;if(!force&&dirty.current&&state.prompt!==saved.current){conflict.current=true;report('另一处已有草稿，当前内容仍保留。请确认后重试保存。');return}saved.current=state.prompt}
      const value=latest.current
      let state:GuideState
      try{state=await guideDraft(token,path,value,revision.current!)}catch(e){
        if(!(e instanceof GuideError&&e.status===409))throw e
        const current=await guideState(path);revision.current=current.revision
        if(current.prompt!==saved.current){conflict.current=true;report('草稿存在冲突，当前输入仍保留。确认后可重试保存。');return}
        state=await guideDraft(token,path,value,current.revision)
      }
      revision.current=state.revision;saved.current=state.prompt;conflict.current=false
      if(alive.current&&pathRef.current===path)report('草稿已保存')
      if(latest.current!==saved.current)retry.current=true
    }catch{if(alive.current)report('草稿保存失败，当前输入仍保留。')}
    finally{inFlight.current=false;if(retry.current){retry.current=false;if(alive.current)setTimeout(()=>void flush(),0)}}
  },[path,token,enabled])
  useEffect(()=>{if(!enabled||!loaded||!dirty.current||prompt===saved.current)return;const timer=setTimeout(()=>void flush(),240);return()=>clearTimeout(timer)},[prompt,loaded,enabled,flush])
  return {prompt,draft:edit,status,loaded,flush,retry:()=>{conflict.current=false;void flush(true)}}
}
