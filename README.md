# 🌿 Floralia Library

**简体中文** · [English](README.en.md) · [在线演示 / Live demo](https://stellablack528.github.io/Floralia-Library/demo.html?lang=zh-CN)

<div align="center">

<img src="https://raw.githubusercontent.com/stellablack528/Floralia-Library/main/assets/floral-header.webp" alt="Floralia Library — Watercolor Botanical Illustration" width="420">

# Floralia Library
### 花与书页 · An AI-Powered Botanical & Literary Library

**Where Flowers Bloom, Stories Unfold.**

*让一朵花，翻开一页书。*

An exploration of **flower recognition, botanical knowledge, and the literature hidden within nature.**

![Status](https://img.shields.io/badge/Status-v1.0.0--beta.1-6B8E75?style=flat-square)
![Dataset](https://img.shields.io/badge/Dataset-Oxford_Flowers17-8BAE91?style=flat-square)
![Frontend](https://img.shields.io/badge/Frontend-Vanilla_JavaScript-769B80?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-A8BFA5?style=flat-square)

</div>

---

## 长期测试版 · v1.0.0-beta.2

离线植物知识库现可独立使用。[查询说明](skills/floralia-botany/README.md) · [本版更新](docs/release-v1.0.0-beta.2.md)

| 体验 | 在线静态版 | 本机完整版 |
| --- | --- | --- |
| 图鉴、花笺和个人花谱 | 1,000 种图鉴、42 张双语馆藏书页，支持样例、收藏、笔记、JSON 备份及本地照片花笺 | 同样支持 |
| 上传照片识花 | 可体验已记录的实测样例。已有匹配的 Bloom 25 ONNX 文件时，可自行加载并识别 25 类花 | 准备 BioCLIP 后可检索 42 类馆藏参考图库和 1,000 种广谱植物 |
| 安装与网络 | HTTPS 网页，可从安卓 Chrome 安装到主屏幕。图鉴首次缓存后可离线使用 | Python 3.12，在 Windows、macOS 或 Linux 启动。含 iNaturalist 对照图缓存和 SQLite 审核发布 |

公开仓库与 Release 暂不附带 Bloom 25 权重。欢迎反馈安卓安装、桌面启动、识花错例和花笺问题。[快速上手](docs/beta-quickstart.md) · [发布验收记录](docs/beta-validation.md) · [提交反馈](https://github.com/stellablack528/Floralia-Library/issues/new/choose)

### 运行截图

**识花台 · 铃兰实测回放。** 展示已记录的 Top-3，向下还可查看 Grad-CAM。照片由 Troi Perkins 拍摄。[iNaturalist 观测记录](https://www.inaturalist.org/observations/367568082) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

![Floralia 识花台与铃兰样例结果](docs/screenshots/identify-sample.png)

**铃兰图鉴 · 双语书页。** 中文书页保留英文名与拉丁学名，可在导航栏切换英文内容。

![铃兰双语图鉴与植物档案](docs/screenshots/lily-folio.png)

**今日花笺 · 安卓模拟视口。** 用荷花样例生成的 PNG，可下载，也可长按预览图保存。

<img src="docs/screenshots/flower-letter-android.png" alt="安卓模拟视口中的荷花花笺预览" width="380">

---

## 📖 About Floralia

**Floralia Library** is a flower-recognition and botanical library that brings together **computer vision, botany, literature, and the history of plant use**.

Inspired by classical European libraries and botanical manuscripts, the project reimagines flower identification as the experience of opening an illustrated book.

A photograph opens a folio with the flower’s scientific identity, distinguishing characteristics, and sourced readings on literature or historical uses.

Rather than ending with a classification label, Floralia aims to invite further exploration.

> *Every flower has a name. Some have stories worth remembering.*

### 🌸 项目简介

**Floralia Library · 花与书页** 是一个融合计算机视觉、植物学与文学文化的花卉智能识别项目。

项目以欧洲古典藏书馆和植物图鉴为设计灵感，将花卉识别转化为一次翻阅书页的体验。

用户上传花卉照片后，可以进入相应的植物资料页面，探索：

- **植物学信息**：中英文名称、学名、科属、形态特征、分布与花期。馆藏书页的实拍图附摄影者、原图和许可证。[植物档案照片说明](docs/knowledge.md#植物档案照片)
- **花卉识别**：基于深度学习的类别预测及 Top-3 候选结果。
- **一句花语**：每种花配一条中英短句，可展开核对传统出处。
- **文学典故**：在诗文、小说、戏剧和有出处的故事中查阅花卉意象。
- **用物史**：了解花、果实等植物部位在饮食、香料和日常工艺中的用途。
- **个人收藏**：保存喜爱的花卉书页，回顾探索记录。

资料馆收录 42 张中英双语书页。本机识花台以 Bloom 25 进行第一轮识别，再按需检索 42 类 BioCLIP 馆藏图库。馆藏未确认时，继续检索 1,000 种植物的零样本文本词典。可在馆藏识花结果或书页中生成并下载今日花笺。**Bloom 30** 可使用实验权重在本机单独试用。[本机识花说明](docs/model.md) · [图库与路由校准](docs/routing_calibration.md) · [广谱名录](data/taxa/README.md)

### 当前开发状态（2026-12）

- Oxford Flowers17 的 0–16 类映射已统一，第一组官方划分已在本地核对；映射和生成脚本见 [`knowledge/classes.json`](knowledge/classes.json)、[`src/prepare_flower17.py`](src/prepare_flower17.py)。原始图片与划分文件不提交到仓库。
- 浏览器模式提供 42 张双语书页、1,000 种图鉴与三个试用样例。加载 Bloom 25 后可上传识别 25 类花。本机完整模式支持 42 类馆藏和 1,000 种广谱识花。文学典故、用物史和已发布的文献摘录均附出处。[试用与验收](#试用与验收) · [资料收录裁定](docs/knowledge.md#资料收录裁定)
- MinerU 4.2.3 文献解析最小闭环已完成：文本 PDF、扫描 PDF、PNG 图片在本机验证，可输出 Markdown、Middle JSON、Structured Content JSON 和来源元数据。用法见 [`docs/mineru.md`](docs/mineru.md)。
- Qt6/QML 文献界面、知识自动提取、识花联动和 RAG 检索仍属于后续阶段。
- SQLite 知识库已具备建表、初始资料导入、CRUD 和 MinerU 解析登记入口。见 [数据库设计](docs/database.md)。
- 本机书页可以用 Hy-MT2 生成英译中初稿，独立审核后展示。见 [本机翻译启动说明](docs/translation.md)。

---

## ✨ Features

### 📷 Flower Recognition · 智能识花

Upload a flower photograph and explore its possible identity.

- Drag-and-drop image upload
- JPG, PNG and WebP support
- Image preview and recognition interaction
- Top-1 prediction and Top-3 candidate display
- Direct navigation to botanical records

The app offers 42 folios in English and Simplified Chinese. The local desk uses Bloom 25, a 42-species BioCLIP reference gallery and a 1,000-species zero-shot plant dictionary. Use a collection match or a folio to make a downloadable PNG flower letter. The browser edition includes three samples and can identify 25 flower categories after a Bloom 25 model is loaded. [Local inference setup](docs/model.md) · [Gallery and routing calibration](docs/routing_calibration.md) · [Plant dictionary](data/taxa/README.md)

The atlas includes 1,000 entries. Of those, 891 have botanical information and 624 cover both biological traits and morphology. [Coverage and publication record](docs/knowledge.md#全量植物资料采集完成)

### 🌿 Botanical Encyclopedia · 植物资料馆

A digital collection inspired by historical botanical encyclopedias.

Each flower entry may contain:

| Category | Description |
|---|---|
| Botanical Identity | Chinese name, English name, scientific name and family |
| Identification | Distinguishing morphological features |
| Distribution & Season | Habitat, distribution and flowering period |
| Literary Heritage | Sourced poetry, fiction, drama and legends |
| History of Use | Documented uses in food, fragrance and everyday crafts |
| Personal Collection | Bookmarks and browsing records |

The collection contains **42 bilingual curated folios**, alongside a searchable atlas of 1,000 plant species.

Scientific names, flowering periods and other botanical details are subject to further source verification.

### 📜 Flowers in Literature · 花与文学

书页的阅读栏收录中国和西方的文学典故与用物史。读者可以在蓝铃花页读英国林地传说与旧书装订的历史，在桂花页读宋词与桂花为茶和糖果添香的记载。条目附出处、定位与相关植物部位。[资料收录裁定](docs/knowledge.md#资料收录裁定)

### 📚 Personal Library · 我的花之书页

A personal space for collecting discoveries.

- Account registration, sign-in, and guest access
- Flower browsing and identification history
- Favourite flower entries
- Per-account local records
- Searchable botanical collection

Reader ledgers (history, discoveries, notes and favourites) are stored locally in IndexedDB. Local account/session information uses browser storage; this is not a cloud account service. Export/import JSON backups are supported.

---

## 🎨 Design Philosophy

Floralia follows the visual language of **classical European botanical illustrations and private libraries**.

The interface combines:

- Soft ivory and parchment backgrounds
- Forest-green typography and navigation
- Muted gold accents
- Elegant serif typography
- Watercolour botanical illustrations
- Book-inspired cards and reading layouts

The intention is to create a digital reading experience that feels like exploring an old botanical manuscript.

**Typography:** Cormorant Garamond · Noto Serif SC · DM Sans

**Design identity:** Botanical · Literary · Classical · Minimal

---

## 🛠 Technology Stack

### Currently Implemented

| Layer | Technologies |
|---|---|
| Frontend | HTML5, CSS3, JavaScript ES2020+ |
| Architecture | Vanilla JavaScript SPA |
| Routing | Custom Hash Router with route guards |
| Persistence | IndexedDB for reader ledgers; browser storage for local sessions; SQLite for the local knowledge base |
| UI Styling | CSS Custom Properties, Responsive Design |
| Assets | WebP, SVG |
| Development Server | Local Python inference server |
| Datasets | Oxford Flowers17 and curated iNaturalist observations |

The Web application requires no JavaScript framework, package manager or build system.

### Libraries and Tools · 已使用的库与工具

| 功能 | 开源项目 | 在 Floralia 中的用途 |
|---|---|---|
| 本机识花 | [PyTorch](https://github.com/pytorch/pytorch), [torchvision](https://github.com/pytorch/vision), [Pillow](https://github.com/python-pillow/Pillow) | Pillow 读取上传的照片。torchvision 提供 ResNet18 和 MobileNetV3-Small 的模型接口与图像预处理。PyTorch 负责训练、推理，并计算 Grad-CAM 所需的梯度。 |
| 数据与评估 | [NumPy](https://github.com/numpy/numpy), [SciPy](https://github.com/scipy/scipy), [scikit-learn](https://github.com/scikit-learn/scikit-learn), [Matplotlib](https://github.com/matplotlib/matplotlib) | NumPy 处理图像和指标数组，SciPy 读取 Oxford 官方的 `.mat` 划分文件，scikit-learn 计算 Macro-F1 等评估指标，Matplotlib 绘制实验图。 |
| 文献解析 | [MinerU](https://github.com/opendatalab/MinerU) | 在独立环境中使用已验证的 MinerU 4.2.3 解析 PDF 或扫描图像，生成带页码信息的 Markdown 和 JSON。 |
| 知识与文献存储 | [SQLite](https://github.com/sqlite/sqlite) | 通过 Python 标准库的 `sqlite3` 保存植物资料、文献来源、摘录和审核记录。 |
| 可选的本机翻译 | [llama.cpp](https://github.com/ggml-org/llama.cpp), [Hy-MT2](https://github.com/Tencent-Hunyuan/Hy-MT2) | llama.cpp 在本机提供推理服务，Hy-MT2-1.8B 生成英文文献摘录的中文译文初稿。 |
| 开发与验收 | [uv](https://github.com/astral-sh/uv), [Playwright](https://github.com/microsoft/playwright), [psutil](https://github.com/giampaolo/psutil) | uv 管理 Python 环境。Playwright 验证浏览器流程和采集实机截图。psutil 用于本机 MinerU 性能测量。 |
| 早期原型 | [Streamlit](https://github.com/streamlit/streamlit) | 用于最初的本机演示原型。当前网页采用原生 HTML、CSS 和 JavaScript。 |

真实识花还需要单独配置 Bloom 模型权重。文献解析和翻译各有独立的运行说明。[本机识花](docs/model.md) · [MinerU](docs/mineru.md) · [本机翻译](docs/translation.md)

---

## 🏛 System Architecture

```mermaid
flowchart TD
    A["User / Reader"] --> B["Floralia Web Interface"]
    B --> C["Authentication & Navigation"]
    C --> D["Flower Identification"]
    C --> E["Botanical Library"]
    C --> F["Personal Collection"]

    D --> G["Image Upload"]
    G --> H["Local Bloom inference"]
    D -. "Static preview" .-> S["Recorded lily-of-the-valley result"]
    H --> I["Top-1 / Top-3 Results"]
    S --> I
    H --> P["Class-specific Grad-CAM"]
    I --> E

    E --> J["Botanical Records"]
    J --> K["Flower Language & Cultural Notes"]

    F --> L[("Browser IndexedDB")]
    D --> L
    E --> L

    M["Oxford Flowers17 / iNaturalist"] --> N["Train and evaluate"]
    N --> H
```

**Architecture notes**

The current frontend consists of independent modules for data, storage, routing, and page rendering.

- `data.js` contains the generated folios and approved public excerpts. `sample.js` contains the recorded sample scores and source information.
- `store.js` encapsulates local account, history and favourite operations.
- `router.js` handles navigation, route parameters and authentication guards.
- `views/` contains the page-specific interfaces.

The local identification page calls `POST /api/identify` and maps returned category keys to the existing folios.

A backend and secure account system will be required before production deployment.

---

## 算法与测试 · Models and Evaluation

1. **迁移学习。** 从 ImageNet 预训练的 ResNet18 出发，用 Oxford Flowers17 官方第一组划分（训练 680、验证 340、测试 340）。A 组只训练分类头，B 组额外训练最后一个残差块的第二个卷积层（`layer4.1.conv2`）。两组都固定主干 BatchNorm 的运行统计量。验证集原图 Top-1 分别为 **90.9%** 和 **93.2%**。
2. **蒸馏对照。** S0 用真实标签训练 MobileNetV3-Small 的分类层。S1 在同样的训练起点增加 B 组教师的软标签，温度为 3，教师损失权重为 0.3。五个随机种子成对重跑后，原图验证集的平均 Macro-F1 为 S0 **0.9446**、S1 **0.9367**，S1 五对中有一对提高。
3. **微调与部署。** S2 用真实标签微调学生模型末尾的 1×1 卷积和分类头。Floralia Bloom 1.0 用 **25% S0 + 75% S2** 合并参数，一次前向计算即可推理。官方第一组测试原图上，混合模型与 S0 的 Top-1 均为 321/340，混合模型的 Top-3 多命中一张。低光、强光、模糊、遮挡和紧裁由同批照片生成，按条件分别统计。[17 类模型与评估说明](docs/model.md)
4. **扩展到 25 类。** Bloom 25 冻结 Bloom 1.0 的特征提取层，只训练新的 25 类输出层。训练混合新旧类别的图片，对所有样本计算按类别加权的交叉熵，并对旧类样本额外计算与旧模型预测分布的 KL 散度。新类照片从 iNaturalist 筛选，按摄影者分组后分成 435 张训练、109 张验证、111 张留出测试。以验证集各类别等权的首选准确率选中第 20 轮，再报告留出集成绩。[重跑命令和逐类结果](docs/bloom25.md)

| 测试集 | 模型 | Top-1 · 首选正确 | Top-3 · 前三命中 |
|---|---|---:|---:|
| Oxford 官方第一组，原有 17 类 340 张 | Bloom 1.0 | 321/340（94.4%） | 336/340（98.8%） |
| 同一批 Oxford 原图 | Bloom 25 | 323/340（95.0%） | 336/340（98.8%） |
| iNaturalist 留出集，新增 8 类 111 张 | Bloom 25 | 90/111（81.1%） | 105/111（94.6%） |

**本机复核。** 另用 6 张 iNaturalist 铃兰照片复核，铃兰排第一 4 张，进入前三 5 张。截图使用的样本排第一（97.2%），走通了 Top-3、Grad-CAM 和书页跳转。另一张样本的第一候选是牡丹（89.1%），铃兰未进入前三。Grad-CAM 对应模型实际看到的 224 × 224 裁剪区域，便于核对它对指定候选使用的图像线索。[截图样本](https://www.inaturalist.org/observations/367568082) · [错例](https://www.inaturalist.org/observations/370312433) · [正式测试逐类结果](docs/bloom25.md)

### 参考论文与用途

#### 识花模型与实验

| 方法 | 在 Floralia 中的实现 | 原论文 |
|---|---|---|
| ResNet18 与迁移学习 | 通过 torchvision 加载 ImageNet 预训练模型，换成 17 类分类头。比较只训练分类头的 A 组与额外微调一个卷积层的 B 组，B 组提供教师预测。 | He 等，2016，[Deep Residual Learning for Image Recognition](https://arxiv.org/abs/1512.03385) |
| MobileNetV3-Small | 通过 torchvision 加载轻量网络。S0 只训练分类头，S2 额外微调末尾的 1×1 卷积。本地识花使用基于此结构的 Bloom 系列模型。 | Howard 等，2019，[Searching for MobileNetV3](https://arxiv.org/abs/1905.02244) |
| 知识蒸馏 | S1 的损失由真实标签的交叉熵和教师预测分布的 KL 散度构成。Bloom 25 扩类时也使用旧模型的预测分布，蒸馏项只计算旧类样本的 17 个原有输出。 | Hinton 等，2015，[Distilling the Knowledge in a Neural Network](https://arxiv.org/abs/1503.02531) |
| AdamW | 训练时根据损失的梯度更新可训练参数，权重衰减与梯度更新分开处理。 | Loshchilov 与 Hutter，2019，[Decoupled Weight Decay Regularization](https://arxiv.org/abs/1711.05101) |
| 预测集成 | 早期对照时分别加权多个模型输出的概率或原始分类分数，检查验证集表现。 | Lakshminarayanan 等，2017，[Deep Ensembles](https://arxiv.org/abs/1612.01474) |
| 参数加权平均 | 在同结构的 S0 与 S2 之间按 25% 和 75% 合并权重，形成一次推理即可运行的 Bloom 1.0。权重比例来自项目自己的对照。 | Wortsman 等，2022，[Model Soups](https://proceedings.mlr.press/v162/wortsman22a.html) |
| Grad-CAM | 针对用户所选候选类别，计算其原始分类分数对末层空间特征图的梯度，用梯度的空间均值为各通道加权并生成热力图。 | Selvaraju 等，2017，[Grad-CAM](https://arxiv.org/abs/1610.02391) |

#### 文献处理、数据集与资料馆

| 模块 | 在 Floralia 中的用途 | 论文或官方资料 |
|---|---|---|
| MinerU 文档解析 | 调用本地 MinerU 4.2.3，将 PDF 或扫描图片解析为 Markdown 和 JSON，供按页预览及选择摘录。 | [MinerU 技术报告](https://arxiv.org/abs/2409.18839) · [运行说明](docs/mineru.md) |
| Hy-MT2 摘录翻译 | 通过 llama.cpp 在本地运行 Hy-MT2-1.8B 的 GGUF 权重，生成英文摘录的中文译文，供审核。 | 腾讯混元，2026，[Hy-MT2 技术报告](https://arxiv.org/abs/2605.22064) · [运行说明](docs/translation.md) |
| 花卉分类数据 | 17 类基线使用 Oxford Flowers17 及其官方第一组划分。新增 8 类使用从 iNaturalist 筛选的实拍照片。 | Nilsback 与 Zisserman，2006，[A Visual Vocabulary for Flower Classification](https://robots.ox.ac.uk/~vgg/publications/2006/Nilsback06/) · [iNaturalist Open Data](https://github.com/inaturalist/inaturalist-open-data) |
| 植物学名与来源 | 参考学名、分类和来源的组织方式。 | Borsch 等，2020，[World Flora Online](https://doi.org/10.1002/tax.12373) |
| 实拍环境与逐类评估 | 参考用自然环境观察照片开展植物辨识，以及按类别报告样本量与识别难点。 | Joly 等，2014，[Interactive Plant Identification Based on Social Image Data](https://www.documentation.ird.fr/hor/PAR00012198) · Garcin 等，2021，[Pl@ntNet-300K](https://datasets-benchmarks-proceedings.neurips.cc/paper_files/paper/2021/hash/7e7757b1e12abcb736ab9a754ffb617a-Abstract-round2.html) |

蒸馏与参数混合是将论文方法应用于花卉识别的对照实验。逐轮、逐种子与逐图日志保存在本机。[训练脚本](src/train_bloom25.py) · [数据审计](reports/data_audit.md) · [测试汇总](docs/bloom25.md)

---

## 📂 Project Structure

```text
Floralia-Library/
├── README.md
├── index.html                  # Web application entry point
├── css/
├── js/                         # Views, routing and generated folio data
├── assets/                     # Illustrations and screenshots
├── knowledge/                  # Botanical and cultural sources
├── src/                        # Inference, training and document processing
├── tests/
├── docs/                       # Setup and evaluation notes
└── reports/                    # Dataset audit and category mapping
```

Local datasets and model checkpoints are stored outside Git. The local development copy can also serve frontend files from a `web/` directory.

---

## 🚀 Getting Started

**v1.0.0-beta.2 有两条上手路径。** 浏览器模式可以直接试用三组样例、图鉴、个人花谱和本地照片花笺，已有 Bloom 25 文件可用于浏览器端识别 25 类花。本机完整模式可从上游准备 BioCLIP，再用 `start.bat` 或 `sh start.sh` 启动 42 类馆藏、1,000 种广谱识花、对照图代理与 SQLite 审核发布。首次离线使用前请等待缓存完成。[两种模式的安装步骤与第三方署名](docs/beta-quickstart.md) · [更新日志](CHANGELOG.md)

安卓 Chrome 在 HTTPS 页面可从菜单安装到主屏幕。公开版暂不提供 Bloom 25 权重下载。冷启动下载失败时可通过环境变量指定可信镜像，问题反馈可从页脚复制诊断信息。[启动、网络重试与反馈](docs/beta-quickstart.md) · [Bloom 25 权重来源和发布状态](docs/browser-trial.md#权重来源和发布状态)

### Prerequisites

- Python 3.12 with PyTorch, Torchvision and Pillow for local inference
- A modern browser such as Chrome, Edge or Firefox

No Node.js or npm installation is required.

### 1. Clone the Repository

```bash
git clone https://github.com/stellablack528/Floralia-Library.git
cd Floralia-Library
```

### 2. Choose a mode

For the browser edition, serve the static files over HTTPS or on loopback. Browse the atlas, try the samples, or load a Bloom 25 ONNX file you already have. For the full local edition, install the Python 3.12 dependencies, download upstream BioCLIP and launch with `start.bat` on Windows or `sh start.sh` on macOS/Linux. [Full setup and offline behavior](docs/beta-quickstart.md)

## 试用与验收

### 静态版 · 三组快捷试用

在最新版项目根目录打开 PowerShell，运行静态预览。使用 uv 管理 Python 时，可把 `py -3.12` 换成 `& (uv python find 3.12)`。

```powershell
py -3.12 src/serve_browser_trial.py --port 8512
```

1. 打开 [静态识花台](http://127.0.0.1:8512/#/identify)，点「以游客身份进入」和「试用铃兰识别」。
2. 核对标签「实测结果回放」，前三候选应为**铃兰 97.2%、荷花 1.2%、桂花 1.1%**。下方显示模型使用的裁剪图，以及针对铃兰的 Grad-CAM 热力图。
3. 点「查看铃兰书页」，核对花语「愿幸福归来」和植物档案。点「English」可检查英文界面。照片出处与许可在照片下方，裁剪与叠加发生在模型输入图及热力图中。[iNaturalist 观测记录](https://www.inaturalist.org/observations/367568082) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

另可点击「对比桃花和梅花」查看书页差异，或点「预览荷花花笺」下载 PNG。浏览器端可加载已有的 Bloom 25 ONNX 文件做真实识别。首次通过手动入口加载 ONNX Runtime Web 需要联网。[Windows CPU 指南](docs/windows-cpu.md)

另提供基于 Bloom 25 的本机浏览器试验。ONNX Runtime Web 直接在浏览器计算 Top-3，50 张对照图的候选排序与 PyTorch 一致。[浏览器试验、复跑与授权核查](docs/browser-trial.md)

本机 Python 识花台还可并列显示 BioCLIP 参考图库候选。图库现有 42 个书页类别、130 张参考照片，逐张记录摄影者、来源和许可。Bloom 25 低分转交时，BioCLIP 可以检索到原有类别的参考图。[图库清单](data/bioclip_gallery/manifest.json) · [分组评测与 CPU 基准](docs/routing_calibration.md)

在已有 Bloom CPU 环境中，用以下命令准备 BioCLIP（ViT-B/16）、离线建库和启动服务。每次更新图库后重新建库，再重启服务加载索引。服务启动时将向量矩阵读入内存，上传时只编码当前照片。[BioCLIP 官方模型](https://huggingface.co/imageomics/bioclip)

```powershell
python -m pip install -r requirements-bioclip.txt
hf download imageomics/bioclip open_clip_config.json open_clip_pytorch_model.bin --revision ce901ab3c6a913f9e9ef94ce6d27761069f4f01c --local-dir models/bioclip/encoder
python src/build_bioclip_index.py
python src/build_taxa_text_index.py
python src/serve_floralia.py --port 8513
```

打开 [本机识花台](http://127.0.0.1:8513/#/identify) 后，网页通过 `GET /api/health` 探测本机服务。接口返回 `status`、索引 SHA-256、物种和参考图数量、生效阈值、CPU 线程数，以及 BioCLIP、Grad-CAM、浏览器 ONNX 和本机翻译服务的可用状态。主页服务离线时，静态页面可用已准备的本地 ONNX 资源运行 Bloom 25，静态页面可试用三组样例，也可选择已有的 Bloom 25 文件。

识别门槛在 [config/routing.json](config/routing.json) 配置，启动时读取。`bloom_route_min` 低分或用户主动勾选会触发本机图库检索。`T_abs` 是图库最低确认分，`T_margin` 是达到确认分时前两名的最小分差。分差不足会并排提示两种花的辨识特征。可使用 `--routing` 指定另一份配置。

BioCLIP 将标准视图和中心放大视图批量编码，平均后重新做 L2 归一化。候选分数为 `0.75 × 参考图最大余弦相似度 + 0.25 × 物种文本原型余弦相似度`，供图库核对。早期图像索引仍可读取，重跑建库命令后即可启用文本原型。JSON 接口统一使用 `ok`、`data`、`error` 三个字段。成功的参考图片请求返回图片数据，失败仍返回 JSON。

从候选打开「查看书页」，可以核对原文和出处。点「生成今日花笺」浏览预览，再点「下载 PNG」。花笺在浏览器合成，沿用本次上传的照片或书页配图。

馆藏分数低于 `T_abs` 时，同一张图像向量继续和 [1,000 种植物](data/taxa/README.md) 的文本原型比对。预构建命令把多模板编码及 L2 归一化结果存为 `models/bioclip/taxa_text_index.npz` 和同名元数据 JSON，无需训练或收集每种植物的参考图。文本索引可选。缺少索引时仍可使用 Bloom 和馆藏功能。

| 接口 | 广谱识别字段 |
| --- | --- |
| `GET /api/health` | `taxa_species_count`、`taxa_routing`、`modules.open_taxa` |
| `POST /api/bioclip` | 馆藏命中为 `source: "curated_gallery"`。广谱候选为 `source: "open_taxa"`，附 `taxa_status`、`taxa_score`、最多三条 `taxa_candidates`。条目附物种编号、三种名称、科属、分数、名录来源及可选书页标识 |
| `GET /api/taxon/preview?species_id=inat-122521` | 最多两张带出处、署名和许可的 iNaturalist 研究级实拍缩略图。缓存保存在 `data/raw/taxa-previews/`，外部请求只提交物种编号 |
| `POST /api/taxon/drafts` | 本机网页提交 `{"species_id":"inat-122521"}`。SQLite 保存待审分类信息，重复请求返回同一草稿 |

[广谱阈值](config/taxa_routing.json) 以余弦相似度给出高匹配、相近参考或暂未识别。识花后可展开候选查图，点「收录为馆藏草稿」加入待审队列。可运行 `python src/curate_catalog.py pending` 查找，`show <编号>` 查看内容，`revise <编号> <补全后的书页 JSON>` 补充内容后再审核。草稿待审期间不会发布到资料馆。

广谱识别结果可直接打开植物详情。资料馆的「浏览广谱图鉴」也支持按名称或科属查找。详情页展示有出处的双语植物资料、同属或同科文学延伸和可下载的花笺。批量采集、语料待审和发布方法见知识库说明。[广谱图鉴与采集步骤](docs/knowledge.md#广谱植物图鉴)

当前 1,000 个图鉴条目中，891 种有植物资料，其中 624 种同时覆盖生物属性和外形特征。[采集统计与发布记录](docs/knowledge.md#全量植物资料采集完成)

「我的足迹」保存识别历史、缩略图、点亮进度、收藏与笔记，支持导出 JSON 和从备份合并恢复。浏览器完成离线缓存后可以断网查询图鉴。Bloom 25 实拍识别需要本机已有模型和运行时文件，广谱识花需要启动本机服务，首次查询外部对照图需要联网。[个人花谱、离线使用与发布自检](docs/atlas-release.md)

用一张已随仓库提供的图片测双尺度 CPU 耗时。Windows/Linux x86-64 的本机环境用 OpenVINO FP32 加速查询图像编码，OpenVINO 无法初始化时会使用 PyTorch FP32。计时前会完成模型加载、编译和预热。命令输出实际后端，分别计时解码加编码、向量检索加排序。默认查询中位数超过 500 ms 会返回非零退出码。[OpenVINO CPU 线程说明](https://docs.openvino.ai/2026/openvino-workflow/running-inference/inference-devices-and-modes/cpu-device/performance-hint-and-thread-scheduling.html)

```powershell
python src/benchmark_bioclip_index.py data/bioclip_gallery/cosmos-bipinnatus/23657659.jpg --repeats 20
python src/benchmark_bioclip_index.py data/bioclip_gallery/cosmos-bipinnatus/23657659.jpg --taxa-index models/bioclip/taxa_text_index.npz --repeats 30
```

全量图库的查询基准使用铃兰实拍图。i5-12500H 上用 4 个 CPU 线程和 OpenVINO FP32，预热后查询 30 次，中位数为 356.8 ms，P95 为 405.8 ms。计时包括解码、双尺度编码及检索。在线路径还有 HTTP 和页面渲染开销。[基准与路由实验](docs/routing_calibration.md)

千种词典建库后约占 2.26 MB，其中向量矩阵为 1.90 MB。以一张馆藏外的君子兰实拍图运行 30 次，4 线程 OpenVINO FP32 的查询中位数为 284.2 ms，P95 为 287.9 ms。其中千种词典的余弦检索与排序中位数为 0.28 ms。同设备另一轮运行的总中位数为 554.8 ms。以上为本机模型计时，iNaturalist 对照图在识别结果显示后异步加载。

用 6 种馆藏外植物的各 2 张 iNaturalist 照片检查 BioCLIP 两层交接。君子兰、龟背竹、白鹤芋的 6 张照片进入广谱词典，首选均正确。蓝雪花、光叶子花、万寿菊的 6 张照片被馆藏层提前接收。Edge 验证了龟背竹从 Bloom 自动转交、显示对照图并反复保存同一条待审草稿的流程。深度检索的猫照片触发拒识。广谱阈值是根据这批小样本试用结果设定的初始值，图库提前接收仍会影响馆藏外识别。[样例龟背竹](https://www.inaturalist.org/observations/419763605) · [样例君子兰](https://www.inaturalist.org/observations/419210984) · [非植物对照照片](https://commons.wikimedia.org/wiki/File:Cat03.jpg)

### P1 · 文献摘录与实拍对照

1. **验收公开摘录。** 在静态预览打开[雪滴花书页](http://127.0.0.1:8512/#/library/snowdrop)，滑到「文献摘录」。核对 Jane Loudon 的原文和中文整理，点「查看原文」定位到 PDF 第 20 页。该书页同时保留植物档案、花语和文学条目。
2. **发布书页。** 在本机书页打开「审核文献摘录」，核对并通过后点击「发布更新到书页」。也可以运行 `python src/sync_web_cards.py`。发布程序从统一的 SQLite 主库生成 `js/data.js`，校验识别类别对应的书页，并列出定位待核对的旧资料。刷新网页即可查看新内容。[合流与发布说明](docs/knowledge.md#发布已审核的文献摘录)
3. **查看或复跑实拍验收。** 报告包含修订后的 147 张样本、分组与逐类结果。85 张旧类实拍上，Bloom 25 首选正确 75 张，Bloom 30 为 72 张。具备本机 `locked-v2.json`、图片及权重时，可按报告命令重跑。公开源码提供评估代码和汇总报告。[P1 实拍验收报告](docs/field-evaluation.md)

---

## 📊 Development Progress

### ✅ Completed

- [x] Floralia-inspired classical botanical interface
- [x] Responsive, framework-free Web application
- [x] Custom Hash Router and authentication guards
- [x] Local demonstration account registration and login
- [x] Drag-and-drop image upload and preview
- [x] Recorded Bloom 25 sample with Top-3, Grad-CAM and a direct folio link
- [x] Top-1 and Top-3 result presentation
- [x] 42 bilingual botanical and literary folios with downloadable flower letters
- [x] Source-linked literary and historical-use entries
- [x] Searchable botanical records
- [x] Personal history and favourites
- [x] Per-account local data separation
- [x] Global notification system

### 🚧 In Progress / Next Steps

- [x] Audit the official dataset split and complete the ResNet18 transfer-learning comparison
- [x] Compare student variants across five random seeds and report held-out metrics
- [ ] Evaluate low-confidence prediction handling
- [x] Integrate real inference into the local Web interface
- [x] Generate and display Grad-CAM explanations

### 🌱 Future Development

- [ ] Verify scientific names and botanical records
- [ ] Build a sourced literary and mythology collection
- [ ] Expand supported flower categories
- [ ] Explore Oxford Flowers102
- [ ] Investigate probability calibration and unknown-class detection
- [ ] Implement a backend authentication system
- [ ] Enable cross-device collection synchronisation
- [ ] Automate experimental reporting and visualisation

---

## 📚 Botanical & Literary Sources

Floralia treats botanical identification and cultural interpretation as related but distinct domains.

**Botanical references**

- [Plants of the World Online — Royal Botanic Gardens, Kew](https://powo.science.kew.org/)
- [Flora of China](https://www.iplant.cn/frps)
- Oxford Flowers17 dataset

**Literary references**

- [Project Gutenberg](https://www.gutenberg.org/)
- [Chinese Text Project](https://ctext.org/)

Flower-language interpretations may vary across historical periods, regions and literary traditions.

Scientific identification is also distinct from a dataset's broad classification labels. Botanical records and literary references will be verified progressively, and unsupported claims will remain explicitly marked as pending.

---

## 🎯 Project Vision

Floralia Library is both a software engineering project and an exploration of how technology can make natural history more engaging.

Its development brings together three complementary goals:

**Computer Vision** — Build and evaluate a reproducible flower-classification pipeline.

**Knowledge Organisation** — Transform classification results into structured, accessible botanical records.

**Digital Humanities** — Connect scientific information with the cultural and literary histories of flowers.

The long-term vision is a personal botanical library where users can discover a flower, learn to recognise it, and explore the stories associated with it.

---

## 👩‍💻 Author

Created and maintained by [@stellablack528](https://github.com/stellablack528).

OpenAI Codex assisted with code implementation, testing, and documentation.

Feedback, suggestions, and code reviews are welcome.

---

## 📄 License

The source code is licensed under the MIT License. Third-party photos and their resized copies follow the individual licenses credited in the folios or with the sample. [Code license](LICENSE) · [Photo credits and licenses](docs/knowledge.md#植物档案照片)

---

<div align="center">

### 🌷 Floralia Library

*Where Flowers Bloom, Stories Unfold.*

**A little library for flowers, knowledge, and the stories they carry.**

</div>
