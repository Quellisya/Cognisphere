# 渲染代码来源和离线边界

浏览器只从本机端口读取两份获准的原始 GLB、两份相机合同派生的数值、本站 HTML/CSS/JS 和一份打包后的 JS 库。UI、导入校验、尺寸/表面测量、相机适配、测试脚本和可复现的轻型本地服务均为本项目程序。此页没有用相机原图、视频、外链纹理或个人工作区。

- **Three.js 0.187.0，MIT**：发行包自带的 WebGLRenderer、GLTFLoader 和 OrbitControls，固定为项目已有前端锁文件的准确版本。代码在 [vendor/three.r187.js](vendor/three.r187.js)，原许可在 [vendor/THREE-LICENSE.txt](vendor/THREE-LICENSE.txt)。不是项目原创美术，也没有将引擎选型提前为 A5 结论。
- **Rolldown 1.5.1**：仅构建依赖，不随页面执行。再生 vendor：在具有仓库锁定依赖的本机执行 `node bundle-vendor.mjs <frontend/node_modules的路径>`；不会去联网下载。Node、浏览器、Blender、Python/Pillow/websockets 均未被嵌入此查看器。
- 所比较的原始模型、纹理及源文件归各样件的原创来源说明。打包库许可证不替代整个项目的授权说明。
