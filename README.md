# 网页版块转 A4 文档

一个本地运行的小工具：把网页内容转换成 **A4 Word**，或把网页版块 **原样截图排版成 A4 PDF**。提供两种使用方式：

1. **跨浏览器 Web 版**：用 Edge、Chrome、Firefox 等浏览器打开本地控制台即可。
2. **Chromium 浏览器扩展**：在网页上右键，自动识别带框版块，也支持手动框选和调整边界。

> 所有处理均在本地完成，不上传网页内容。服务默认只监听 `127.0.0.1:8765`。

## 功能

- 网页整页 → 按 A4 模板排版、可继续编辑的 Word。
- 网页选区 / 粘贴文字 → A4 Word。
- 自动识别带边框、底色、阴影或圆角的版块。
- 点击候选版块，原样截图生成 PDF。
- 在整页预览上手动拖拽框选。
- 追加多个区域时按外接矩形合并，保留相对位置。
- 长版块自动切分为多页 A4，不压缩成一页。
- 保留网页字体、配色、表格、图片、红头印章等视觉信息。

## 快速开始

### 方式一：Windows 便携包

解压 `web2docx-1.0.0-windows-portable.zip`，双击：

```text
start-portable.bat
```

浏览器会自动打开本地控制台。点击页面顶部“打开跨浏览器版”，输入网址即可。

便携包已包含 Python、Node.js、Pandoc 和运行依赖，无需单独安装。仍需本机安装 Edge 或 Chrome。

### 方式二：源码运行

环境要求：

- Windows 10/11
- Python 3.11+
- Node.js 20+
- Microsoft Edge 或 Google Chrome
- Pandoc 3.x（仅 Word 转换需要）

步骤：

```bat
setup.bat
start.bat
```

如果系统已有 Pandoc，请将其放到 `tools\pandoc-3.15\pandoc.exe`。便携包已内置，无需配置。

## 跨浏览器 Web 版

1. 启动服务后打开 <http://127.0.0.1:8765/web>。
2. 输入网页地址，点击“检测版块并预览”。
3. 点击左侧候选版块，或在右侧预览图上拖拽框选。
4. 如需把未识别内容圈入，勾选“追加框选”后再拖拽；程序会取已选区域与新区域的外接矩形。
5. 点击“原样生成 A4 PDF”。

PDF 同时保存在 `out\` 文件夹。

## 浏览器扩展

1. 先启动本地服务。
2. 打开 Edge/Chrome 的扩展管理页，开启“开发人员模式”。
3. 选择“加载已解压的扩展程序”，选择本项目的 `extension` 文件夹。
4. 在网页上右键：
   - “选择网页版块 → 原样生成 A4 PDF”：自动识别后选择版块。
   - “手动框选/调整版块 → 生成 A4 PDF”：拖拽框选，支持 8 个边界手柄和追加区域。
   - 选中文字后右键“将框选内容转换成 A4 文档”：生成可编辑 Word。

扩展使用 `debugger` 权限进行高质量截图，因此仅适用于 Chromium 系浏览器；不想安装扩展时使用 Web 版即可。

## 输出说明

- **Word**：通过 Pandoc + `A4-reference.docx` 生成，适合交给领导继续修改。
- **PDF**：通过浏览器原样截图生成，视觉保真度高，但文字不可直接编辑。
- A4 页面为 `595.28 × 841.89 pt`，PDF 内容区四周留 10mm 白边。

## 常见问题

**检测不到版块？**
在右侧预览图上手动拖拽框选即可。

**版块过高？**
当前单次截图上限为 9000px。超过该高度时，请分成多个区域分别生成，或先手动框选其中一部分。

**Word 转换提示缺少 Pandoc？**
使用完整便携包，或把 Pandoc 放到 `tools\pandoc-3.15\pandoc.exe`。

**关闭窗口后无法使用？**
本地服务依赖命令行窗口运行；关闭窗口即停止服务。

## 开发与验证

```bat
python -m py_compile server.py web2docx pdfutil.py
node --check browser-tools\browser_worker.js
node --check extension\background.js
```

`tests\sample_page.html` 和 `tests\tall_page.html` 是测试页。启动测试页服务后可运行：

```bat
python -m http.server 8766 --bind 127.0.0.1 --directory tests
node tests\ui_smoke.js
```

## 隐私与安全

- 服务只监听本机回环地址。
- 网页由本机 Edge/Chrome 渲染，内容不经过第三方服务器。
- 发布目录不包含 `out\`、`.cache\`、用户真实文档或测试生成物。

## 许可

本项目代码采用 MIT 许可。Pandoc、Node.js、Python 及第三方依赖分别遵循各自许可，详见 `LICENSE`。
