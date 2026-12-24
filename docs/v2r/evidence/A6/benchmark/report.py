"""Generate the A6 evidence index/report after all measurements, never before."""
import argparse,hashlib,json,os,shutil
from pathlib import Path
from PIL import Image,ImageDraw,ImageStat,ImageChops
from check_runs import A6,inspect,sha,load
E=['three-webgl','three-webgpu','babylon']
names={'three-webgl':'Three WebGL2','three-webgpu':'Three 原生 WebGPU','babylon':'Babylon WebGL2'}
def main():
 captures={}
 for p in (A6/'results').iterdir():
  if (p/'capture.json').exists() and load(p/'capture.json')['passed']:
   d=inspect(p);k=d['engine'],d['mode'],d['nodes'];assert k not in captures;captures[k]=(p,d)
 keys=[(e,m,n) for e in E for m,n in [('locked',100),('locked',1000),('locked',10000),('adaptive',10000)]]
 assert set(captures)==set(keys)
 table=['|候选|档位 / 探针|rAF Hz|p50 / p95 / p99（ms）|最慢（ms）|>33.4ms 帧数|最低整秒帧数|首个可绘帧（s）|','|---|---|---:|---|---:|---:|---:|---:|']
 cold=['|候选（锁定 10k）|本地资源读取 + 哈希（ms）|引擎导入（ms）|适配器建立（ms）|首帧绘制、队列排空及等待（ms）|','|---|---:|---:|---:|---:|']
 prim={};trans={};dates=[];temps=[];fps=[];long=0;one=9999
 for e,m,n in keys:
  p,d=captures[e,m,n];s=d['stats'];t=d['setup'];dates+=[d['start'],d['end']];temps.extend(v['tempC'] for v in d['hardware']);one=min(one,s['oneSecondWindowMinFPS']);long+=s['over33_4ms']
  table.append(f"|[{names[e]}](results/{p.name}/capture.json)|{'锁定' if m=='locked' else '自动'} / {n:,}|{s['effectiveFPS']:.2f}|{s['medianMs']} / {s['p95Ms']} / {s['p99Ms']}|{s['worstMs']}|{s['over33_4ms']}/{s['count']}|{s['oneSecondWindowMinFPS']}|{t['navigationToFirstReadyMs']/1000:.2f}|")
  if m=='adaptive':trans[e]=len(d['transitions'])
  if m=='locked' and n==10000:
   prim[e]=(p,d);cold.append(f"|{names[e]}|{t['assetsMs']:.1f}|{t['importMs']:.1f}|{t['adapterMs']:.1f}|{t['firstReadyFrameMs']:.1f}|")
 # An evidence contact sheet consists strictly of real, untouched aspect-ratio downscales
 # of successful fixed 10k inputs, not painted concept art. Original links remain in each row.
 positions=(0,2,3,4);thumb=(344,215);sheet=Image.new('RGB',(4*thumb[0],3*(thumb[1]+25)),(20,26,38));draw=ImageDraw.Draw(sheet)
 for i,e in enumerate(E):
  p,_=prim[e]
  for j,idx in enumerate(positions):
   source=Image.open(p/f'pose-{idx}.png').convert('RGB');im=source.resize(thumb,Image.Resampling.LANCZOS);x=j*thumb[0];y=i*(thumb[1]+25);sheet.paste(im,(x,y+25));draw.text((x+7,y+4),f"{e}  /  {['Coast','Dense district','E1 at 1m','Hall entrance'][j]}",fill='white')
 out=A6/'real-render-comparison.jpg';sheet.save(out,'JPEG',quality=91,subsampling=0)
 def delta(e,n):
  ao=Image.open(prim['three-webgl'][0]/f'pose-{n}.png').convert('RGB').resize((240,150));bo=Image.open(prim[e][0]/f'pose-{n}.png').convert('RGB').resize((240,150))
  return sum(ImageStat.Stat(ImageChops.difference(ao,bo)).mean)/3
 n0=prim['three-webgpu'][1]['initial']['native'];proof=n0['observedQueue'];chrome=prim['three-webgl'][1]['chrome'];w=prim['three-webgl'][1]['cdpGPU']['devices'][0];pvalid=prim['babylon'][0].name
 parts=['# A6 实测｜滨海雨夜三条 Web 渲染路径','',
 '## 结论与适用范围','',
 '下一阶段采用 **Three.js r187 的共享场景管线**：在本次验证的 NVIDIA 桌面路径优先用原生 WebGPU；保留明确标示的 WebGL2 兼容路径。不要在 WebGPU 试验中悄悄改用 WebGL：检测不到原生设备与交换纹理时，该路径视为不支持。算法、资产、选取坐标与质量规则在两个 Three 后端共用，不为某一台机器维护两套城市。',
 '选型依据不只是平均速度：两者在四个对照机位保持造型与近景材质的一致，Three 原生 WebGPU 在本机主要 10k 航线上启动和帧尾开销较小。Babylon 官方 glTF 路径是真实备选，但灯光 uniform 的硬件上限需要额外处理，且不同原生 BRDF、环境照明与 PCF 实现引入可见差异。没有必要只为单项速度领先就另建一套材质调校或拾取实现。此处没有宣布 WebGPU 在所有浏览器/硬件上优于 WebGL2。','',
 '## 条件与程序','',
 f'本次记录：{min(dates)} 至 {max(dates)}（UTC）；Windows，{chrome}，{w["deviceString"]}，驱动 {w["driverVersion"]}。离线应用、独立空浏览器配置、回环只读服务、拒绝外网代理。无应用外部页面请求、运行异常或报错的记录才计入。浏览器背景服务可能碰到拒绝代理；不等于游戏对外发送了数据。温度取样范围 {min(temps)}–{max(temps)} °C，硬件任务强制互斥、逐次冷却。',
 '期望：相同城市 GLB、三件 A5 真资产、天气/光源与六个机位；原生 2560×1600（DPR 1）、无 MSAA、无动态缩放。锁定档分别 100、1,000、10,000 个逻辑知识探针，自动档 10,000 个；每条路线 16.5 秒，先运行冷首帧并独立计时，再测航行。每个组合实测一次，无重复试验统计显著性；后台负载、系统文件缓存与驱动缓存可能影响结果。首帧成本不是下载时间，rAF 不是 GPU 时间或物理显示器刷新证明。',
 f'WebGL2 使用实际 ANGLE/D3D11 上下文、真实 drawingBuffer；原生 WebGPU 确认 GPUDevice、GPUQueue、GPUCanvasContext 同一配置；原生适配器自报 {n0["adapter"]["vendor"]}/{n0["adapter"]["architecture"]}（型号字符串为空，不据此发明型号）。首帧真实队列 {proof["calls"]} 次提交、{proof["commandBuffers"]} 个命令缓冲，交换纹理 {proof["swapTexture"]["width"]}×{proof["swapTexture"]["height"]}。只观察首帧，非全程替换计时器。','',
 '## 同路线完整结果','',*table,'',
 f'三条候选的 12 次有效试验中，最低完整 1 秒帧数为 **{one}**；合计 **{long}** 个帧间隔超过 33.4 ms。因此不能说每一帧均满足 30 FPS，也不能用这 16.5 秒代替整城/长期/弱机测试。探针数量是加载前缀，不是同时可见建筑数；单轮高点数有时比低点数更快，不能由此推导负载越大越快。见每组 frames.json 的全部 dtMs、每秒分箱、CPU submit 与慢帧所在机位。','',
 '### 冷启动与卡顿','',*cold,'','上述各阶段不是网络端到端性能承诺；基础开销还包含页面解析、初始化和等待浏览器下一帧。最慢单帧与超过预算的数量直接列于上表，不把初次编译延迟摊入平均值。','',
 '## 同机位画面与操作','', '![三条路径相同场景真实截图，列依次为海湾、密集区、地标 1 米、研究入口](real-render-comparison.jpg)','',
 '每行都来自该候选有效 locked / 10000 的原始 PNG，仅按相同比例缩小、拼排并在画外标注；不是 Blender 离线渲染。原尺寸见各自结果目录。对照远景，三个候选的海岸弯折、山脊、中央巨环和街道位置一致；Babylon 有效版的远山比两条 Three 路径明显更暗，街区前后层次也不同。近看 E1，修复 uniform 后黄铜亮带与螺栓重新清楚可见，门框、铭牌与接缝位置对齐。BRDF、雾、阴影与环境卷积均是可能的画面差异来源，这次对照不把差异武断归于单个因素。',
 '以 Three WebGL2 为参照，四机位缩至 240×150 后 RGB 平均绝对差（0–255，仅便于定位差异，不作为艺术质量分）：Three WebGPU '+ ' / '.join(f'{delta("three-webgpu",n):.2f}' for n in positions)+'；Babylon '+ ' / '.join(f'{delta("babylon",n):.2f}' for n in positions)+'。',
 '三条路径均完成中文控件真实点击、拖动环绕、滚轮缩放和复位。locked / 1000 的 workbench.png 保留中文面板：真实键盘选中 E1 机位并点击画布中央，回执含模型标识、网格、米制射线距离。定时期间的节点/引擎/档位/机位禁改，尝试变更节点仍保持原数。没有把“绘制的实例数”写成“真正可见并贡献像素的点数”。','',
 '## 自动适配的真实边界','', '路线中自动降档次数：'+ '，'.join(f'{names[e]} {trans[e]}' for e in E)+'。当前样本未触发的档位不会充作自动切换。另在计时结束后相同密集机位明确调用策略 L0–L3 示范其实际渲染设置，收据位于各 adaptive / 10000 的 offRoutePolicyCheck；此项不计入上表速度。', 'L0 雨 2048、阴影边长 2048、12 灯；L1 只把雨降至 1024；L2 再将阴影降至 1024；L3 再将点灯降至 5。Three 逐一检查四组远景的可见层级和近景网格/材质引用；Babylon 的保护合计值实际比较每个网格的几何、材质和顶点/索引数，但单列的远景组数来自配置，不是逐组屏幕可见数。结合冻结地景、适配器仅修改上述三项的源码、原生画面与缓冲记录判断是否保持场景，不能据此声称每组均在每帧产生可见像素。真实相机检查和 CPU 首撞数据见 [公共试验场](common/README.md)。','',
 '## 不得采用的成绩与未覆盖项','',f'- [Babylon 首次作废记录](results/babylon-locked-10000-01/capture.json)：着色器链接因顶点 uniform block 上限（12）而降级。虽然浏览器显示画面且有速度数据，不能作为公平对照。修正为同 WebGL2 的普通 uniform 上传，不减少灯、材质或工作量；[有效重跑](results/{pvalid}/capture.json)要无页面/着色器错误才纳入。',
 '- 性能样本是同一台机器的硬件浏览器，不是手机、内嵌 WebView 全面认证。真实手部交互的自动化记录不能代替创造者首轮审美验收；整城与星球、A7 建筑库、复杂动画/粒子与最终 G0 不在本单。','',
 '复核入口：[操作与采集](benchmark/README.md)、[独立审查](review.md)、[逐帧复算器](benchmark/check_runs.py)。']
 (A6/'report.md').write_bytes(('\n'.join(parts)+'\n').encode('utf8'))
if __name__=='__main__':main()

