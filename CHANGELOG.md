# 更新日志

## v1.0.0-beta.1 · 长期测试版

- 浏览器模式可以从 HTTPS 或本机静态站点运行已配置的 Bloom 25，也可加载本人持有的已核对 ONNX 文件。识花台提供铃兰识别回放、桃花与梅花图鉴对照和荷花花笺三项样例。
- 本机完整模式提供 42 类馆藏图库、1,000 种广谱识花、iNaturalist 对照图缓存以及 SQLite 审核发布。Windows 使用 `start.bat`，macOS 和 Linux 使用 `start.sh`。
- 上传支持自动方向和长边缩放。浏览器可读取 HEIC 时转存为 JPEG，解码失败时给出转换与相机设置提示。花笺提供 PNG 下载、可长按保存的图片和本地照片选图入口。
- IndexedDB 个人花谱支持 JSON 备份与合并恢复。离线缓存使用 beta 发行版本号，图鉴搜索和详情可在首次缓存完成后断网访问。
- 安卓 Chrome 可安装到主屏幕。应用内浏览器会提示用系统浏览器打开。缓存更新由用户点击刷新触发。
- 本机启动支持按需安装、下载固定版本 BioCLIP 和选择空闲端口。下载源可通过环境变量配置。页脚可复制脱敏诊断，GitHub 提供软件问题和识花错认模板。
- 验证 GitHub Pages 项目子路径的安装条件与 32 个图鉴分片的离线缓存。补齐分享元数据、手机安全区和换端口后的 JSON 导入链接。README 增加双模式对照和三张运行截图。

### 使用限制和待核验项

- 公开仓库与 Release 暂不附带 Bloom 25 权重。静态版提供样例、图鉴、个人花谱和本地照片花笺。已有匹配的 ONNX 文件可自行加载。本机完整模式可使用从上游取得的 BioCLIP 权重。
- 首次安装依赖、取得模型和查询新 iNaturalist 对照图需要联网。1,000 种图鉴中有 109 份植物资料暂空。
- 真机待测包括 iPhone Safari 拍照与 HEIC、iOS 长按保存、Android Chrome 相册选图、真机断网冷启动、移动端备份恢复。macOS 和 Linux 的启动脚本还需在对应系统安装验证。

欢迎反馈安卓与桌面端遇到的问题。[发布验收记录](docs/beta-validation.md) · [提交反馈](https://github.com/stellablack528/Floralia-Library/issues/new/choose)
