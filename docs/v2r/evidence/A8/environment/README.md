# A8 环境时钟与天气状态

范围：[#120](https://github.com/Quellisya/Cognisphere/issues/120)、M24–25。此模块只负责隔离工作台的环境状态，不是正式个人工作区、学习计时、奖励或 A9 离线施工。场景渲染由 A8 运行器取得同一份实时读数。这里没有 GPU／Blender 操作、网络或产品读写接口。

## 约定和运行边界

- 每颗行星以稳定 ID 保存一个版本化模拟环境记录。机器学习行星 P-ML-01 的样板日长为 1200 环境秒；其他行星的日长及气候种子由 ID 确定。显示的 HH:mm 是海湾的行星时钟，不是本机时区或学习时钟。
- 倍速为 0.25／1／4／16／60×。正在运行的环境按真实经过的墙钟时间换算，重开从已保存的锚点继续。暂停或锁定时环境时钟、程序天气和风向不前进，离线期间不追赶；解锁保留之前的暂停状态和设置速度。调整时刻只改昼夜相位，不倒放天气历程。
- 光照锁定包含该行星的同一个日照向量、环境时刻和所有生态在该时刻的天气。不误锁另一行星，也不擦除各生态自己的天气覆盖；换生态仍可观察不同当地天气。锁定时拒绝改时、改天、调速、暂停或预设，不由飞行、页面初始化或重开改写锁。明确解锁后才能改动。
- 晨曦／正午／黄昏／夜晚／雨后为同机位对照预设：应用后暂停时钟，仅覆盖当前选中生态的天气；雨后在同一正午光向下保持湿润，不下雨。恢复流逝须明确点「继续环境时间」，恢复天气变化须选择「跟随当地天气」。
- 同一个行星时刻只计算一个归一化日向量，+X 东、+Y 为海湾径向上、−Z 北。太阳光线方向为该向量的反向。低空、大气与轨道共用该世界向量，不因局部天气重设太阳；局部阴云可衰减光线。局部降雨、湿润、雾、风由合法的生态 ID 与可复现时序决定。气候过渡用同一时钟采样的双生态混合，连续改变云雨雾而非改太阳。
- 数据只读写 `cognisphere.v2r.a8.environment.v1.<planetId>`，每颗星球一个键；使用固定版本、字段与 ID。非法 JSON、版本、行星、时间窗或类型进入默认状态，读取不覆盖坏记录。浏览器禁止存储或失效时继续内存运行，控制面板提示不可持久化。普通帧采样不写入。有效用户操作会保存，运行器也可在首次进入或离页选择 checkpoint 保存；多标签互相写入不在样板范围。
- API 不接收学习服务、核验记录、计划、资源或施工数据；即使环境时间跨越数周、重开或切换不同的时间与天气，也不会推进任何学习/施工时钟。CPU 测试用同一个存储适配器安放独立的学习记录哨兵，断言内容不变且读写范围只有 A8 键。生产端持久化隔离仍按独立验收关口复核。

## 运行器接口

~~~js
import { createEnvironment, environmentStorageKey } from '../environment/environment.mjs';
import { mountEnvironmentControls } from '../environment/controls.mjs';

const planetId = 'P-ML-01';
let biomeId = 'coast'; // 世界/地形提供的当前生态 ID
const env = createEnvironment(); // 内含安全的 localStorage 探测，无存储也可运行
const controls = mountEnvironmentControls({
  root: document.querySelector('#environment'),
  env,
  getPlanetId: () => planetId,
  getBiomeId: () => biomeId,
  // 可传 biomeChoices: [{id:'coast',label:'滨海'}, …] 指明独立天气调节范围
  onChange(frame, { action, result }) { /* 只更新 A8 渲染、回执和控件 */ },
});

const current = env.frame(planetId, biomeId);
const blend = env.frameBlend(planetId, 'coast', 'ridge', 0.25);
// 逐帧渲染从 current/blend 读；约每 100ms 调 controls.sync(current) 即可。
controls.sync(current);
~~~

`env.frame()` 返回只读读数：行星/生态 ID、`phase`（午夜为 0，正午为 0.5）、`hhmm`、`daySec`、`elapsedSec`、`speed`、`effectiveRate`、`paused`、`locked`、`sunDirection`、弧度 `solarElevation`、`daylight`、0–1 直射 `sunIntensity`、归一化 sRGB `sunColor`、`weather` 与 `weatherOverride`、0–1 `cloudCover`/`precipitation`/`wetness`/`haze`、水平米/秒 `wind:[x,z]`、`weatherT`（环境秒，可驱动气象动效）、`persistence`。 `frameBlend` 混合气候数值，输出的天气名称取主生态且 `transition` 保留两边及权重；例如穿越雨云边缘时不按标签硬关整个雨幕。

| `env.apply(planetId, action)` 的 type | 数据与效果 |
| --- | --- |
| preset | {preset: dawn/noon/dusk/night/after-rain, biomeId}，一期固定对照并暂停，天气仅作用该生态 |
| weather | {weather: auto/clear/cloudy/rain/after-rain, biomeId}；auto 清除本生态覆盖 |
| time | {phase: 0≤phase<1}，改相位，不动天气进程 |
| speed | {speed: 0.25/1/4/16/60}，连续换速 |
| pause | {paused: true/false}，连续暂停/继续 |
| lock | {locked: true/false}，持久冻结/释放；不改原 paused |
| 其它 | 返回 ok:false，不消费请求、不写入 |

结果 `{ok, reason, persisted, frame}`：区分拒绝、仅内存生效或真正持久化。可注入 `createEnvironment({storage, now})` 提供独立存储/假墙钟测试；可显式 `env.checkpoint(planetId)` 保存当前锚点，不必逐帧保存。用新实例或实际页面重开测试恢复；`reload` 只清掉该控制器中的已缓存记录并原地重读，不能当作实机重开证据。一次系统时钟向后调整不倒拨读数；跨重开遇到早于保存锚点的设备时间，保持锚点直到时钟追上，防止重复计入。

## 测试与浏览器复验入口

运行 CPU 单测：`node --test docs/v2r/evidence/A8/environment/test-environment.mjs`。覆盖独立行星/生态、天气过渡、五预设、同一日照、暂停/倍速、离线恢复、锁后禁止修改、坏记录/存储不可用/墙钟回拨，以及同存储中的学习哨兵字节不变。

运行器可实机复验以下步骤，保留固定镜头和真实绘制缓冲：
1. 由飞行选定同一个海湾验收机位，依次点击 `#preset-dawn/noon/dusk/night/after-rain`（分别使用完整 ID），查看五个环境读数和五张真实渲染画面，确认只改变环境而非相机坐标或资产。雨后和正午太阳向量相同，前者湿润、不下雨。
2. 在滨海 `#env-weather` 设为下雨，换到另一生态或在可选 `#env-biome` 调节范围中选择山地设晴朗，再回滨海核对上一设置仍在；行星相位和共享日向量不因区划切换重置。
3. 用 `#env-pause` 把已暂停的预设改为运行，用 `#env-speed` 选择较高倍速，观察 HH:mm 确实前进；按 `#env-lock` 后确认相位、天气、风与禁用控件状态。真实页面 reload／同一持久浏览器环境中重开同源页面，确认 `locked:true, persistence:loaded`、相位和天气等于锁定时；手动解锁才允许设置和继续。
4. 面板 `.a8-environment-controls` 的 data-* 包含 planet-id、biome-id、edit-biome-id、phase、time、weather、weather-override、edit-weather-override、paused、locked、speed、persistence；`#env-status` 可阅读。建议浏览器回执另记录源码导出的当前环境帧，以核对真实日向量和降雨/湿度。独立哨兵与所有写键也应在回执中核对。
5. 负控可只在测试页损坏 `environmentStorageKey(planetId)` 所指的 A8 模拟记录再重开，确认控件可调整、视景不会崩溃、未读写其他键。改变正式学习记录来测隔离不在授权范围内。
