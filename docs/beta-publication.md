# v1.0.0-beta.1 发布命令

在仓库根目录打开 PowerShell，并用 Python 3.12 创建项目虚拟环境。确认发布范围后执行以下命令，将 beta 改动推送到 `main`。

```powershell
$Python = Join-Path (Get-Location) '.venv/Scripts/python.exe'
$paths = @(
  '.gitattributes', '.nojekyll', '.github/ISSUE_TEMPLATE/bug.yml', '.github/ISSUE_TEMPLATE/identification.yml',
  'README.md', 'CHANGELOG.md', 'assets/bloom25.json', 'assets/app/icon-192.png', 'assets/app/icon-512.png', 'css/style.css',
  'docs/beta-quickstart.md', 'docs/beta-publication.md', 'docs/beta-validation.md',
  'docs/browser-trial.md', 'docs/release-v1.0.0-beta.1.md', 'docs/windows-cpu.md', 'index.html',
  'docs/screenshots/identify-sample.png', 'docs/screenshots/lily-folio.png', 'docs/screenshots/flower-letter-android.png',
  'js/app.js', 'js/browser-inference.js', 'js/flower-letter.js', 'js/local-service.js', 'js/photo.js', 'js/router.js',
  'js/runtime-store.js', 'js/site.js', 'js/user_db.js',
  'js/views/history.js', 'js/views/identify.js', 'js/views/library.js', 'manifest.webmanifest', 'requirements.txt',
  'scripts/start_full.py', 'scripts/verify_release.py', 'src/serve_browser_trial.py',
  'src/serve_floralia.py', 'src/taxon_knowledge.py', 'start.bat', 'start.sh', 'sw.js',
  'tests/check_beta.cjs', 'tests/check_pages.cjs', 'tests/check_personal_atlas.cjs'
)
if ((git branch --show-current) -ne 'main') { throw '请先确认当前分支为 main。' }
if (@(git diff --cached --name-only).Count -ne 0) { throw '暂存区已有改动，请先核对。' }
& $Python -B -X utf8 scripts/verify_release.py
if ($LASTEXITCODE -ne 0) { throw '发布自检失败。' }
git add -- @paths
if ($LASTEXITCODE -ne 0) { throw '暂存失败。' }
git diff --cached --check
if ($LASTEXITCODE -ne 0) { throw '暂存检查失败。' }
git diff --cached --stat
git commit -m 'feat: prepare Floralia Library v1.0.0 beta'
if ($LASTEXITCODE -ne 0) { throw '提交失败。' }
git push origin main
if ($LASTEXITCODE -ne 0) { throw 'main 推送失败。' }
```

## 核验 GitHub Pages

在仓库的 **Settings → Pages → Build and deployment** 检查发布来源。使用分支发布时，选择 `main` 和 `/(root)`。等待部署成功后，确认项目入口返回 HTTP 200，再用安卓 Chrome 安装应用，从主屏幕打开并测试断网图鉴和花笺下载。[项目入口](https://stellablack528.github.io/Floralia-Library/) · [GitHub Pages 发布来源](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

## 创建标签和预发行

Pages 返回 HTTP 200 且安卓真机复核通过后，再确认创建标签与预发行。以下命令需要已安装并登录的 GitHub CLI，并在仓库根目录运行。

```powershell
$Tag = 'v1.0.0-beta.1'
gh auth status
if ($LASTEXITCODE -ne 0) { throw '请先用 gh auth login 登录 GitHub。' }
git fetch origin main
if ($LASTEXITCODE -ne 0) { throw '远程 main 检查失败。' }
if ((git rev-parse HEAD) -ne (git rev-parse origin/main)) { throw '请先确认本地提交与远程 main 一致。' }
git tag -a $Tag -m 'Floralia Library v1.0.0-beta.1'
if ($LASTEXITCODE -ne 0) { throw '标签创建失败。' }
git push origin "refs/tags/$Tag"
if ($LASTEXITCODE -ne 0) { throw '标签推送失败。' }
New-Item -ItemType Directory -Force data/processed/release | Out-Null
$Package = 'data/processed/release/Floralia-Library-v1.0.0-beta.1.zip'
git archive --format=zip --prefix=Floralia-Library/ --output=$Package $Tag
if ($LASTEXITCODE -ne 0) { throw '发行包生成失败。' }
gh release create $Tag $Package --repo stellablack528/Floralia-Library --verify-tag --prerelease --title 'Floralia Library v1.0.0-beta.1 · 长期测试版' --notes-file docs/release-v1.0.0-beta.1.md
if ($LASTEXITCODE -ne 0) { throw 'GitHub Release 创建失败。' }
```
