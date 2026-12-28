# Bloom 25 浏览器识花试验

静态服务提供 ONNX 模型和运行时。选中的照片在浏览器中解码、预处理和计算，随后显示前三候选及书页链接。本机 Python 入口提供候选 Grad-CAM，静态入口提供铃兰回放、桃花与梅花对照和荷花花笺。通过 HTTPS 或本机 HTTP 打开后，也可选择已有的 Bloom 25 模型文件。首次从浏览器选择模型时会联网加载固定版本的运行时。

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
| MobileNetV3-Small 底模 | torchvision 的 `IMAGENET1K_V1`，文件为 `mobilenet_v3_small-047dcff4.pth`。项目先用它训练 17 类 S0 与 S2，再按 25%/75% 合成 Bloom 1.0，继续训练 Bloom 25。torchvision 提醒预训练权重可能有单独条款或受训练数据条款约束。[MobileNetV3-Small](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.mobilenet_v3_small.html) · [权重说明](https://docs.pytorch.org/vision/main/models#general-information-on-pre-trained-weights) · [项目训练记录](model.md) |
| ResNet18 教师 | 17 类蒸馏实验中的教师用 torchvision 的 `IMAGENET1K_V1`（`resnet18-f37072fd.pth`）初始化，再用 Oxford 数据适配。Bloom 25 的旧类蒸馏直接使用 Bloom 1.0 的输出。教师文件没有打包进入 Bloom 25 ONNX。[教师训练脚本](../src/flower17_baseline.py) · [ResNet18 文档](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.resnet18.html) |
| ImageNet-1K | 上述两个 torchvision 权重的预训练来源。ImageNet 官网对通过其渠道获取的图像数据库列出非商业研究、教育等使用条件。数据库条款与具体权重的分发授权需分别核对。[ImageNet 数据下载与条款](https://www.image-net.org/download) |
| Oxford Flowers17 | 旧 17 类使用第一组官方划分中的 680 张训练图。官方数据页提供图片、划分与论文，未找到明确覆盖本项目训练后权重公开分发的说明。[Oxford 数据页](https://www.robots.ox.ac.uk/~vgg/data/flowers/17/index.html) · [项目训练记录](bloom25.md) |
| iNaturalist 实拍补充 | 其余 8 类共有 435 张训练照片。项目训练清单记录了 273 张 CC BY、69 张 CC0、27 张 CC BY-SA、65 张 CC BY-NC、1 张 CC BY-NC-SA。媒体许可逐图核对。BY 涉及署名，SA 涉及共享演绎材料时采取同样或兼容的许可，NC 限制商业用途，CC0 为权利放弃声明。照片许可是否影响具体权重及其公开分发仍待确认。[iNaturalist 媒体许可](https://help.inaturalist.org/en/support/solutions/articles/151000169918-can-i-use-the-photos-and-sounds-that-are-posted-on-inaturalist-) · [Creative Commons 关于训练的指引](https://creativecommons.org/using-cc-licensed-works-for-ai-training-2/) |

公开网站和发行包暂不提供 Bloom 25 权重下载。已有匹配的 ONNX 文件可在浏览器自行加载，未加载时可体验三组样例及完整图鉴。将同一份训练参数转换为 ONNX 不会改变其来源。以上是供发布决策使用的来源记录，照片、底模和训练后权重的条款需分开核对。本机完整模式使用独立的上游 BioCLIP。[BioCLIP 模型卡](https://huggingface.co/imageomics/bioclip)
