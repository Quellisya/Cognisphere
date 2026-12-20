import { createContext, useContext, useRef, useState, useEffect } from 'react'
import './display.css'
const english:Record<string,string> = {
  "备份与迁移": "Backup and migration",
  "导出工作区备份": "Export workspace backup",
  "只恢复到尚不存在的新目录。不会替换已有工作区，不含服务密钥。": "Choose a new folder that does not yet exist. Existing workspaces are preserved. Service keys are excluded.",
  "备份文件": "Backup file",
  "新工作区绝对路径": "New workspace absolute path",
  "恢复并打开新工作区": "Restore and open workspace",
  "备份已生成": "Backup created",
  "操作失败。请检查备份文件和新目录；原工作区未被替换。": "Check the backup and the new folder. Your workspace is unchanged.",
  "备份已恢复到 ": "Backup restored to ",
  "，但未切换工作区。请从“打开工作区”选择该目录，无需再次导入。": ". Open that folder using Open workspace. You do not need to import it again.",
  "称号": "Title",
  "隐藏称号": "Hide title",
  "星图开拓者": "Star map pioneer",
  "星图记录者": "Star map recorder",
  "称号仅作纪念，不影响功能。累计不扣除，不设消费或断签惩罚。": "Titles are commemorative only and do not affect features. Progress is never spent or lost for missing a day.",
  "个性化": "Personalization",
  "回复语言": "Reply language",
  "回复风格": "Reply style",
  "自动": "Automatic",
  "默认": "Default",
  "中文": "Chinese",
  "英文": "English",
  "简洁": "Concise",
  "详细": "Detailed",
  "启发式": "Guided",
  "服务地址": "Service address",
  "模型名称": "Model name",
  "消息": "Message",
  "发送": "Send",
  "在线 API": "Online API",
  "本地兼容服务": "Local compatible service",
  "跳过": "Skip",
  "配置 AI": "Configure AI",
  "AI 助手": "AI assistant",
  "测试连接": "Test connection",
  "切换服务": "Switch service",
  "附加资料": "Attach material",
  "不附加": "No attachment",
  "记住这条消息": "Remember this message",
  "记忆内容": "Memory text",
  "删除记忆": "Delete memory",
  "补齐结构": "Complete structure",
  "讨论星系": "Discuss galaxy",
  "讨论长期目标": "Discuss a long-term goal",
  "发现类比": "Discover analogy",
  "暂无类比航线": "No analogy routes yet",
  "连接成功": "Connection successful",
  "正在连接…": "Connecting…",
  "严格本地，禁止发送": "Local only; sending is prohibited",
  "任务模型留空时沿用默认模型。连通性检查始终使用默认模型。": "Leave task models blank to use the default. Connection tests always use the default model."
,
  "开启你的知识宇宙": "Start your knowledge universe",
  "演示宇宙": "Demo universe",
  "我的知识宇宙": "My knowledge universe",
  "本机使用，无需登录": "Runs locally. No sign-in needed.",
  "示例节点不会写入你的宇宙": "Demo nodes are never saved to your universe.",
  "尚无知识节点": "No knowledge nodes yet.",
  "退出演示": "Exit demo",
  "体验演示宇宙": "Explore demo",
  "进入空白宇宙": "Enter empty universe",
  "创建工作区": "Create workspace",
  "认知核心": "Cognitive core",
  "纯净模式": "Distraction-free mode",
  "退出纯净模式": "Exit distraction-free mode",
  "低性能模式": "Low graphics",
  "知识星图": "Knowledge map",
  "探索计划": "Exploration plans",
  "认知核验": "Knowledge checks",
  "记忆回响": "Memory echoes",
  "五空间": "Five spaces",
  "统一输入": "Command input",
  "关闭": "Close",
  "搜索": "Search",
  "搜索空间": "Search spaces",
  "星图导航": "Map navigation",
  "回到星图，查看知识节点之间的联系。": "View connections between knowledge nodes.",
  "暂无计划。可从一个想探索的主题开始。": "No plans yet. Start with a topic to explore.",
  "暂无待核验的知识节点。": "No knowledge nodes awaiting checks.",
  "今天没有到期的复习任务。": "No reviews due today.",
  "完成首次核验后，在这里回顾认知变化。": "Complete your first check to review your progress here.",
  "主宇宙名称": "Universe name",
  "本地目录": "Local folder",
  "创建并进入": "Create and enter",
  "取消": "Cancel",
  "新目录或空目录的绝对路径": "Absolute path to a new or empty folder",
  "没有匹配的空间，请尝试其他关键词。": "No spaces match. Try another search.",
  "搜索空间，或输入“带我去数学星系”": "Search spaces by name",
  "打开中心天体画像": "Open core profile",
  "新建星系": "New galaxy",
  "新建天体": "New object",
  "编辑星图": "Edit map",
  "撤销星系导入": "Undo galaxy import",
  "无法创建工作区，请检查名称、本机服务及目录是否为空且可写。": "Cannot create workspace. Check the name, local service, and that the folder is empty and writable."
}
export const DisplayContext=createContext((s:string)=>s)
export const useText=()=>useContext(DisplayContext)
export function useDisplay() {
  const [lang,setLang]=useState(()=>localStorage.getItem('interface-language')==='en'?'en':'zh-CN')
  const t=(s:string)=>lang==='en'?english[s]??s:s
  useEffect(()=>{document.documentElement.lang=lang; document.title=lang==='en'?'Cognisphere · Knowledge universe':'知穹 · 个人知识宇宙'},[lang])
  const [override,setOverride]=useState(()=>localStorage.getItem('interface-motion'))
  const [system,setSystem]=useState(()=>window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false)
  useEffect(()=>{
    const media=window.matchMedia?.('(prefers-reduced-motion: reduce)')
    const update=()=>setSystem(media?.matches ?? false)
    media?.addEventListener('change',update)
    return ()=>media?.removeEventListener('change',update)
  },[])
  const reduced=override===null?system:override==='reduce'
  const dialog=useRef<HTMLDialogElement>(null)
  const panel=<><button type="button" className="display-trigger" onClick={()=>dialog.current?.showModal()}>显示偏好 / Display</button>
    <dialog ref={dialog} className="display-dialog" aria-label="显示偏好 / Display">
      <label>界面语言 / Interface language<select value={lang} onChange={e=>{localStorage.setItem('interface-language',e.target.value);setLang(e.target.value)}}>
        <option value="zh-CN">简体中文</option><option value="en">English</option></select></label>
      <label><input type="checkbox" checked={reduced} onChange={e=>{
        const value=e.target.checked?'reduce':'normal'
        localStorage.setItem('interface-motion',value);setOverride(value)
      }}/>减少动态 / Reduce motion</label>
      <output role="status">{lang==='en'?(reduced?'Reduced motion':'Standard motion'):(reduced?'已减少动态':'标准动态')}</output>
      <button onClick={()=>{localStorage.removeItem('interface-motion');setOverride(null)}}>{lang==='en'?'Follow system':'跟随系统'}</button>
      <button onClick={()=>dialog.current?.close()}>{lang==='en'?'Close settings':'关闭显示偏好'}</button>
    </dialog></>
  return {t,panel,reduced,parallaxOverride:override===null?undefined:reduced}
}
