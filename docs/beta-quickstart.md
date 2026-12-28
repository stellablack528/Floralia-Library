# v1.0.0-beta.1 快速上手

## 浏览器模式

通过 HTTPS 打开静态版并选「以游客身份进入」。识花台提供铃兰识别回放、桃花与梅花对照、荷花花笺。「花卉资料馆 → 浏览广谱图鉴」可搜索 1,000 种植物。「我的足迹」提供收藏、笔记和 JSON 备份。也可以打开任一图鉴，在「生成今日花笺」里点「使用我的照片」。

公开版暂不附带 Bloom 25 权重。已有匹配的 `bloom25.onnx` 时，可在识花台选择文件，用自己的照片识别 25 类。首次通过该入口加载运行时需联网。部署者也可放置已有的模型、配套 `bloom25.json` 和运行时目录。[浏览器运行时准备方式与权重来源](browser-trial.md#权重来源和发布状态)

安卓 Chrome 中打开 HTTPS 站点，可从浏览器菜单选择「添加到主屏幕」或「安装应用」。从图标打开时会使用独立窗口。微信、QQ 和小红书内置浏览器会提醒转到系统浏览器。个人花谱保存在原浏览器与原网址下，换浏览器或端口前可在「我的足迹」导出 JSON。发现新版本时，先保存正在编辑的内容，再点页面上的刷新按钮。

GitHub Pages 部署到项目子路径时，请使用带末尾斜杠的 `/Floralia-Library/` 入口。仓库根目录提供 `.nojekyll`，可直接托管静态文件。计划地址为 `https://stellablack528.github.io/Floralia-Library/`，需等待 Pages 部署完成。

状态栏显示图鉴是否已缓存。首次缓存完成后可离线查阅图鉴。浏览器推理还需要模型和 ONNX Runtime Web 已缓存。HTTPS 和 `http://127.0.0.1` 支持应用离线缓存。在项目内直接双击 `index.html` 时，请改从 HTTP/HTTPS 打开完整图鉴和上传入口。[安全上下文说明](https://developer.mozilla.org/en-US/docs/Web/Security/Secure_Contexts)

## 本机完整模式

源码发行包包含启动脚本、固定版本的主要依赖、42 类图库参考图、1,000 种名录和生成索引的脚本。首次安装需要 Python 3.12、网络和可用磁盘空间。BioCLIP 大文件从上游下载，参考图库和广谱文本索引在本地生成。

在 Windows PowerShell 进入解压后的项目目录，运行以下命令。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\hf.exe download imageomics/bioclip open_clip_config.json open_clip_pytorch_model.bin --revision ce901ab3c6a913f9e9ef94ce6d27761069f4f01c --local-dir models/bioclip/encoder
.\start.bat
```

在 macOS 或 Linux 的 Bash 中运行下面命令。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/hf download imageomics/bioclip open_clip_config.json open_clip_pytorch_model.bin --revision ce901ab3c6a913f9e9ef94ce6d27761069f4f01c --local-dir models/bioclip/encoder
sh start.sh
```

打开终端显示的地址，默认是 `http://127.0.0.1:8501/`。端口冲突时可指定 `--port 8513`，或用 `--auto-port` 让启动脚本选择空闲端口。可用 `FLORALIA_PYTHON` 指定已有环境，或用 `--encoder` 指向本机已有权重目录。首次启动会构建缺失索引。索引版本冲突时用 `--rebuild-indexes` 重建。

更换端口后，可直接打开终端输出的「导入 JSON」地址。首次进入时可选择游客身份，或登录新地址上的本地账号。页面会跳到恢复按钮，点击后选择已导出的备份文件。

未配置 Bloom 检查点时，直接运行 42 类馆藏和 1,000 种广谱识花。已有 Bloom 25 文件可放到 `models/experiments/floralia-bloom25/`，同时提供 `best.pt` 和 `best.sha256`。配置后可使用 Bloom 第一层和 Grad-CAM。首次建立的 SQLite 从公开图鉴恢复植物资料及公开文化条目。需要 PDF 解析时，可另行配置 MinerU。[MinerU 指南](mineru.md)

本机服务仅监听电脑的回环地址。手机可通过 HTTPS 使用静态模式。新外部对照图需要联网，缓存过的图片可以由本机代理提供。

### 国内网络与失败重试

以下环境变量都是可选的网络故障重试方式。默认安装和下载仍使用上游源，项目未将第三方镜像设为默认值。

建好 Python 3.12 虚拟环境后，可通过 `start.bat --install-deps --download-model` 或 `sh start.sh --install-deps --download-model` 完成上面的依赖安装、上游权重下载和启动步骤。

- pip 下载缓慢时，在当前终端设置 `PIP_INDEX_URL` 为你信任的 PyPI 镜像地址，再重跑 `--install-deps`。可通过 `PIP_EXTRA_INDEX_URL` 添加提供相同版本 CPU wheel 的索引。CPU 依赖仍保留 PyTorch 官方额外索引。可设置 `PIP_TIMEOUT=60` 和 `PIP_RETRIES=5`，或换到可访问该索引的网络重试。
- BioCLIP 下载失败时，可设置 `HF_ENDPOINT` 为你信任且支持 Hugging Face API 的镜像入口，通过 `HF_HUB_ETAG_TIMEOUT=30` 和 `HF_HUB_DOWNLOAD_TIMEOUT=90` 增加下载等待时间。重跑 `--download-model` 会复用已完成文件。也可把上方固定版本的配置与权重下载到同一目录，再使用 `--encoder` 指定该目录。[pip 配置](https://pip.pypa.io/en/stable/topics/configuration/) · [Hugging Face Hub 环境变量](https://huggingface.co/docs/huggingface_hub/en/package_reference/environment_variables)
- PowerShell 用 `$env:变量名 = '值'` 设置当前会话。macOS 和 Linux 用 `export 变量名='值'`。取消镜像设置后，命令会恢复使用默认源。

遇到问题可点页脚「反馈与诊断」复制版本、运行模式、浏览器、当前缓存版本与最近一次错误类型。可自行将这些信息粘贴到 GitHub 的「软件问题」或「识花错认」模板。

## 第三方署名

| 项目 | 用途 |
| --- | --- |
| [BioCLIP / Imageomics](https://github.com/Imageomics/BioCLIP) | 视觉特征和广谱植物识别。上游提供权重和模型卡。 |
| [iNaturalist](https://www.inaturalist.org/) | 物种编号和植物照片。照片按逐图署名与许可使用。 |
| [MediaWiki](https://www.mediawiki.org/wiki/API:Main_page) · [Wikidata](https://www.wikidata.org/wiki/Wikidata:Licensing) | 部分植物资料来源，字段保留出处。 |
| [chinese-poetry](https://github.com/chinese-poetry/chinese-poetry) | 中国诗词审核候选的语料入口。 |
| [Project Gutenberg](https://www.gutenberg.org/) | 西方文献与花语候选的原文和出处。 |
| [ONNX Runtime Web](https://onnxruntime.ai/docs/tutorials/web/) | Bloom 25 的浏览器推理运行时。 |

项目代码采用现有 [MIT 协议](../LICENSE)。照片、文献和权重按各自的来源与许可使用。
