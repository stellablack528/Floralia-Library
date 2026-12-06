# Bloom 25 浏览器识花试验

静态服务提供 ONNX 模型和运行时。选中的照片在浏览器中解码、预处理和计算，随后显示前三候选及书页链接。本机 Python 入口提供候选 Grad-CAM，静态默认入口提供铃兰实测回放。

## 本机运行

在仓库根目录按指南准备 Python 环境和已获得的 `best.pt` 与同名校验文件，再安装导出依赖并生成模型。[Windows CPU 指南](windows-cpu.md)

```powershell
python -m pip install onnx==1.23.2
python src/export_browser_trial.py models/experiments/floralia-bloom25/best.pt

$trial = 'models/browser-trial'
$package = Join-Path $trial 'onnxruntime-web-1.31.1.tgz'
Invoke-WebRequest 'https://registry.npmjs.org/onnxruntime-web/-/onnxruntime-web-1.31.1.tgz' -OutFile $package
$expected = 'BDCCDB9FBB9AB537247C0C734E9B1D2B1B338B4F2A09FAA58F0DC1CFA27C312C'
if ((Get-FileHash -LiteralPath $package -Algorithm SHA256).Hash -ne $expected) { throw '运行时文件校验失败' }
$runtime = New-Item -ItemType Directory -Force -Path (Join-Path $trial 'runtime')
tar -xf $package -C $runtime.FullName --strip-components 1 `
    package/dist/ort.wasm.min.mjs package/dist/ort-wasm-simd-threaded.mjs package/dist/ort-wasm-simd-threaded.wasm
if ($LASTEXITCODE -ne 0) { throw '运行时解包失败' }
python src/serve_browser_trial.py
```

在 Edge 或 Chrome 打开 [浏览器识花](http://127.0.0.1:8515/?inference=browser#/identify)，以游客身份进入，选择照片后点「开始识别」。可先试仓库里的 `assets/samples/lily-of-the-valley/photo.jpg`，再换成自己的照片。[ONNX Runtime Web 部署说明](https://onnxruntime.ai/docs/tutorials/web/deploy.html)

## 逐图验收

从 P1 锁定清单的旧类照片按类别轮流取样，共 50 张 JPEG，覆盖 11 类。每张图用 Python 生成的输入张量比较 PyTorch 与浏览器 ONNX，再让浏览器从照片开始走完整流程。这样可分别检查模型导出与图像预处理。设备为 Windows、Intel Core i5-12500H，WASM 为单线程。

| 项目 | 桌面 Edge 158.0.4370.61 |
| --- | ---: |
| 相同输入张量的最大原始分数误差 | 0.00002778 |
| 浏览器读图后输入张量与 Python 逐元素相同 | 50/50 |
| 端到端 Top-1 一致 | 50/50 |
| 端到端有序 Top-3 一致 | 50/50 |
| Top-1 命中已标注类别 | 两端均为 43/50 |
| 模型首次加载及会话初始化 | 287 ms（本机静态服务，单次观测） |
| 热启动单张预处理加推理 | 中位数 14.45 ms，P95 18.00 ms |
| FP32 模型 / WASM 二进制 | 6,183,539 / 14,848,852 字节 |

Chrome 的同一批照片也达到 Top-1 和有序 Top-3 均为 50/50。Edge 用 Pixel 7 视口模拟验证 12 张，Top-1 均一致，热启动中位数 16.0 ms。模拟使用电脑 CPU。手机真机和公网初次下载仍需实测。当前体积数据含 FP32 模型及独立的 WASM 文件，端侧速度暂不包含热力图。

复跑时给导出命令加 `--fixtures-from data/raw/floralia-p1/locked-v2.json`，需要本机图片和权重。浏览器测试使用已安装 Playwright 的 Node.js 环境。可用 `PLAYWRIGHT_MODULE` 指定已有模块路径，默认启动 Edge。

```powershell
node tests/check_browser_trial.cjs http://127.0.0.1:8515 models/browser-trial/parity.json
```

## 权重来源和发布状态

| 来源 | 本次核查 |
| --- | --- |
| MobileNetV3-Small 初始化 | torchvision 的 `IMAGENET1K_V1`，文件为 `mobilenet_v3_small-047dcff4.pth`。官方提醒预训练模型可能受独立许可或源数据条款约束。 [Torchvision 预训练权重说明](https://docs.pytorch.org/vision/stable/models.html#general-information-on-pre-trained-weights) |
| Oxford Flowers17 | Bloom 25 训练清单包含 680 张。官方页面和 README 说明了来源和划分，未找到本项目训练后权重的公开分发说明。 [Oxford 数据页](https://www.robots.ox.ac.uk/~vgg/data/flowers/17/index.html) · [数据 README](https://www.robots.ox.ac.uk/~vgg/data/flowers/17/README.txt) |
| iNaturalist 补充图片 | 435 张训练照片中，273 张 CC BY、69 张 CC0、27 张 CC BY-SA、65 张 CC BY-NC、1 张 CC BY-NC-SA。对训练图片和对模型权重的使用需分别核对。 [iNaturalist 开放数据](https://github.com/inaturalist/inaturalist-open-data) · [Creative Commons 训练许可说明](https://creativecommons.org/using-cc-licensed-works-for-ai-training-2/) |

现有资料仍不足以确认 Bloom 25 的公开分发条件。转换为 ONNX 后使用的是同一份训练参数，因此 ONNX 权重、测试图和逐图输入放在本机忽略目录。公开试用可继续使用实测回放。要发布浏览器现场识花，可继续核实现有权重的分发条件，或准备一套模型及训练数据来源均可追溯、分发权限可核对的候选权重，再做浏览器验收。
