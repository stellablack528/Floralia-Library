# Floralia Library v1.0.0-beta.1 · 长期测试版

这是 Floralia Library 面向桌面端与安卓端的长期测试版。可以翻阅 1,000 种植物图鉴与 42 张双语馆藏书页，维护个人花谱，或把喜欢的花做成一张 PNG 花笺。

## 体验方式

- **浏览器模式**可直接搜索图鉴、试用三组样例、管理个人花谱和制作花笺。加载已有的 Bloom 25 模型后，可用自己的照片识别 25 类花卉。首次加载并缓存所需资源后可离线使用。
- **本机完整模式**提供 42 类馆藏图库和 1,000 种广谱识花，并附 iNaturalist 对照图缓存代理和 SQLite 审核发布。Windows 用 `start.bat`，macOS 和 Linux 用 `sh start.sh`。安装步骤见 [beta 快速上手](https://github.com/stellablack528/Floralia-Library/blob/v1.0.0-beta.1/docs/beta-quickstart.md)。
- 手机竖拍照片会按元数据方向显示。花笺可下载 PNG，也可在预览图上长按保存。个人花谱支持 JSON 导出和合并恢复。
- 安卓 Chrome 可从菜单安装到主屏幕。微信、QQ 和小红书内打开时会提示使用系统浏览器。缓存更新就绪后可选择刷新，页脚可复制脱敏诊断到 GitHub 反馈。
- 本机启动支持按需安装依赖、下载固定的 BioCLIP 版本或自动选择空闲端口。下载遇到网络问题时可通过环境变量配置可信镜像。
- 更换本机端口后，可以从终端提示直接打开「导入 JSON 备份」。子路径下的离线图鉴、花笺与个人花谱可在首次缓存后继续使用。

## 测试范围与已知限制

- 公开仓库及发行包暂不附带 Bloom 25 权重。静态版可直接使用样例、图鉴、个人花谱和本地照片花笺。浏览器识花可自行加载已有匹配 ONNX。本机模式从上游取得 BioCLIP 权重。
- Windows 上的 Chrome 159 与 Playwright Firefox 153 通过桌面和窄屏自动化。本机 Chrome 在 `/Floralia-Library/` 下通过安装条件、离线图鉴、花笺下载及 JSON 恢复入口检查。安卓测试使用 Pixel 7 模拟视口。
- 发布数据自检与全部 16 项 Python 测试通过。公开 Pages 地址的可用性待部署后复核。
- 外部对照图首次查询需联网。1,000 种图鉴中 109 种的植物资料暂空。
- iOS Safari 和 Android Chrome 的真机相机、图片保存、离线与备份还需要人工核验。macOS 和 Linux 安装待在对应系统上复测。

欢迎反馈安卓安装、桌面启动、备份恢复和识花错例。可从页脚复制脱敏诊断，再提交反馈。[提交反馈](https://github.com/stellablack528/Floralia-Library/issues/new/choose) · [更新日志](https://github.com/stellablack528/Floralia-Library/blob/v1.0.0-beta.1/CHANGELOG.md) · [验收矩阵](https://github.com/stellablack528/Floralia-Library/blob/v1.0.0-beta.1/docs/beta-validation.md)
