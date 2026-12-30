import {useState} from 'react'
import type {CliManualConnection} from './S10ExternalAgentClient'

/** The bearer never enters props, JSX, DOM, logs, saved drafts or HTTP requests.
 * Nonsecret instructions use the selected loopback transport and task configuration. */
export function S10ManualCLIConnection({connection,tokenAvailable,onCopyToken,onDiscardToken,deadline,clock,active=true}:{
 connection:CliManualConnection;tokenAvailable:boolean;onCopyToken:()=>Promise<boolean>;onDiscardToken:()=>void;deadline:number;clock:number;active?:boolean
}){
 const [notice,setNotice]=useState(''),[copying,setCopying]=useState(false)
 const remaining=Math.max(0,Math.ceil((deadline-clock)/1000))
 async function copy(value:string,label:string){
  try{await navigator.clipboard.writeText(value);setNotice('已复制'+label+'（不含令牌）');return true}catch{setNotice('无法访问剪贴板；可手动选中并复制下方无密钥文本。');return false}
 }
 async function token(){
  if(copying||!active||!remaining||!tokenAvailable)return
  setCopying(true)
  try{const result=await onCopyToken();setNotice(result?'令牌已复制一次，知穹已清除原值。立即粘贴到终端的隐藏输入；随后复制下一条命令会覆盖剪贴板。':'无法复制任务令牌；若仍可用请重试。不要将令牌输入知穹对话或命令行。')}finally{setCopying(false)}
 }
 const i=connection.instructions
 return <section className="s10x-manual" data-testid="v2r-s10-manual-connection" aria-label="自行运行 CLI 的一次性连接">
  <h4>在本机自行连接 CLI</h4>{connection.native&&<p data-testid="v2r-s10-manual-native-path">已选签名原生程序：{connection.native.path} · {connection.native.version}</p>}
  <p className="s10x-muted">{connection.transport==='stdio'?'本次连接使用 stdio（TLS-PSK），需要支持 TLS-PSK 的 Python 3.13 或更新版本。':'本次连接使用原有 HTTP 方式，仅适用于可信本机。'}</p>
  <p className="s10x-muted">请在可信的 PowerShell 与目录中自行运行已登录的官方 CLI。不要把令牌发送给 AI、写入 shell 历史或永久配置。知穹只控制本次 MCP 任务范围，不管理外部程序及其文件、网络、账户和费用。</p>
  {active&&remaining>0?<><p data-testid="v2r-s10-manual-lease">连接时限约 {Math.floor(remaining/60)}:{String(remaining%60).padStart(2,'0')} · 仅本机 · 一次临时授权</p>
   <ol className="s10x-manual-steps">
    <li><strong>先在 PowerShell 运行安全的隐藏输入设置</strong><CopyStep value={i.tokenSetup} label="隐藏输入设置" onCopy={copy}/></li>
    <li><strong>复制一次性任务令牌，然后粘贴进终端提示</strong><p className="s10x-muted">令牌仅用于本地 MCP；终端隐藏输入，不会把原值写入命令。</p>
     <div className="s10x-actions"><code aria-label="任务令牌（遮蔽）">••••••••</code><button type="button" disabled={!tokenAvailable||copying} onClick={()=>void token()}>复制一次性任务令牌</button>{tokenAvailable&&<button type="button" disabled={copying} onClick={()=>{onDiscardToken();setNotice('已清除令牌；不能找回。若未连接，请取消任务并重新授权。')}}>清除令牌</button>}</div>
     {!tokenAvailable&&<p>令牌不可再次复制。如果尚未粘贴到可信终端，请取消任务，撤销旧授权后重新授权；不能重复获取。</p>}
    </li>
    <li><strong>运行以下外部 CLI 连接命令</strong><CopyStep value={i.command} label="CLI 连接命令" onCopy={copy}/><p className="s10x-muted">{connection.native?'请在同一个 Windows PowerShell 5.1 或 PowerShell 7 终端运行完整命令；启动前将重新核验所选绝对路径、签名和 SHA256。不会修改 PATH 或全局配置，若安装变化请撤销本任务。':'请在同一个 Windows PowerShell 5.1 或 PowerShell 7 终端粘贴整行；令牌只从临时环境变量读取。需要可信的官方原生 .exe 在 PATH 中。如果只安装了 npm 或脚本启动器，不要把命令改成 .cmd 或删除 --%；请改用官方原生入口。'}</p></li>
    <li><strong>在 CLI 的交互输入中粘贴本次任务启动语</strong><CopyStep value={i.prompt} label="CLI 任务启动语" onCopy={copy}/><p className="s10x-muted">这是让 CLI 读取受限任务的提示，不是新学习笔记，也不是正式收录。</p></li>
   </ol>
  </>:<p className="s10x-muted">连接步骤已结束或授权不可用。不要重新运行旧连接命令；如已启动 CLI，请先结束该程序。</p>}
  <details><summary>退出 CLI 后清理临时环境变量</summary><CopyStep value={i.cleanup} label="清理命令" onCopy={copy}/><p className="s10x-muted">若剪贴板仍含令牌，请用无敏感内容覆盖它。已经取消或过期的本地任务不能继续访问知识图。</p></details>
  {notice&&<p aria-live="polite">{notice}</p>}
 </section>
}
function CopyStep({value,label,onCopy}:{value:string;label:string;onCopy:(value:string,label:string)=>Promise<boolean>}){return <div className="s10x-manual-command"><code>{value}</code><button type="button" onClick={()=>void onCopy(value,label)}>复制{label}</button></div>}
