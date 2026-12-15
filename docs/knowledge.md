# 花与书页知识库

资料馆收录 42 张中英双语书页，其中 17 张对应 Flower17、8 张来自 Bloom 25 的扩展、5 张来自 Bloom 30，以及最早由 BioCLIP 图库接入的 12 张。现在 42 张书页全部与 BioCLIP 图库联动。植物档案记录科属、可见特征、生境和花期。阅读栏收录文学典故与用物史，每条附作者或机构、出处位置、链接和摘要。[Bloom 30 扩展报告](bloom30.md) · [BioCLIP 图库清单](../data/bioclip_gallery/manifest.json)

## 数据与书页

| 文件 | 用途 |
| --- | --- |
| `knowledge/classes.json` | Flower17 类别编号、中英文显示名与稳定代号。 |
| `knowledge/botanical_profiles.json` | 以同一代号索引的代表植物档案。学名和花期的范围由各条目说明。 |
| `knowledge/cultural_sources.json` | 以 `class_key` 关联的文学、艺术和民俗记录，一种花可以有多条。 |
| `knowledge/extra_folios.json` | 独立书页的花名、别名、植物档案和文化出处，以书页代号索引。 |
| `knowledge/folio_english.json` | 英文植物档案和对应的阅读摘要。 |
| `knowledge/flower_language.json` | 每种花的一句中英花语、出处位置和必要的名称或品种说明。 |
| `knowledge/profile_photos.json` | 42 张实拍图的学名、摄影者、原图、许可证及尺寸。 |
| `data/knowledge/floralia.sqlite3` | 书页、文化条目、文献摘录和审核状态的主库。 |
| `js/data.js` | SQLite 导出的静态网页书页数据。 |
| `src/sync_web_cards.py` | 从主库生成网页数据，校验双语条目、引文和识别书页。 |

在项目根目录运行 `python src/sync_web_cards.py` 即可更新书页数据。资料馆支持按花名、学名、作品名和文化关键词搜索。花卉类别保留数据集的原始含义，书页明确标注“代表植物”。例如番红花页展示 *Crocus vernus*，文化栏把剑桥大学的香料史明确关联到同属的 *C. sativus*。文学及民俗摘要注明作品或传统的语境。

现有知识 JSON 用于首次建库和保留原始整理记录。合流后，书页编辑和文献审核写入 SQLite，静态站读取发布后的 `js/data.js`。已纳入 Bloom 的类别编号由 `src/flower_catalog.py` 指定。42 张书页都能在本机登记和审核文献。

## 植物档案照片

每页配一张该页代表植物的开花实拍。按原图记录核对学名、摄影者和照片本身的授权，书页图注直接链接到原图页及对应的许可证。iNaturalist 照片的观测链接也保留在来源清单中，用于追溯植物识别记录。[iNaturalist 照片授权说明](https://help.inaturalist.org/en/support/solutions/articles/151000169918) · [Wikimedia Commons 春番红花原图](https://commons.wikimedia.org/wiki/File:Crocus_vernus.jpg)

`assets/botany/` 存放缩放并转换成 WebP 的网页副本。这些照片按各图标示的许可证分发。带 `NC` 的图片仅可非商业使用，带 `SA` 的缩放副本沿用原图许可证。项目代码的 MIT 许可证与照片授权分别适用。更换配图时同时更新主库中的署名和许可字段及同代号的 WebP，再执行 `python src/sync_web_cards.py`。

## 发布已审核的文献摘录

在本机版打开任意书页的「审核文献摘录」，核对来源作品、PDF 页码和原文后通过审核，再点击「发布更新到书页」。界面显示书页、文化记录及已发布摘录数量。刷新即可查看最新版。命令行执行相同的发布流程。

```powershell
python src/sync_web_cards.py
```

程序只读主库。文献中的摘录达到 `approved` 才会发布，译文单独审核。新通过的摘录必须具有来源作品名、确定的 PDF 页码和出处类型。旧文化记录中待核对的定位会逐条打印警告。Bloom 25 或 BioCLIP 缺少对应书页时，发布失败并保留上一版文件。首次建库使用现有书页和已公开的历史摘录作为迁移资料。已合流的主库直接使用已有数据。

需要撤回摘录时，将其在主库的审核状态改为待审或退回，然后重新发布。已部署的静态站会在部署新版 `js/data.js` 后更新。

### 新书页与文化记录

用 `src/curate_catalog.py` 把草稿录入同一个 SQLite 主库。审核前可用 `pending` 查找草稿编号，用 `show <编号>` 查看入库的内容，然后用 `approve <编号>` 保存审核决定。整个审核在一个事务内完成。校验失败时，草稿继续待审。

```powershell
python src/curate_catalog.py stage folio <书页代号> <书页草稿.json>
python src/curate_catalog.py stage culture <书页代号> <文化草稿.json>
python src/curate_catalog.py pending
python src/curate_catalog.py show <草稿编号>
python src/curate_catalog.py approve <草稿编号>
python src/sync_web_cards.py
```

书页草稿使用 `js/data.js` 中单张书页的数据结构，附中英文资料、配图和来源。文化草稿包含 `record` 和 `translation`，对应书页的单条 `culture` 和 `english.culture`。逐条填写 `provenance_type` 和具体页码、卷章或诗句位置。审核通过后可用网页的「发布更新到书页」按钮生成同一份前端数据。

## 资料收录裁定

1. **文学典故**收录中国和西方的诗文、小说、戏剧、神话或有来源的民间故事。植物须在原文或故事中有明确作用。记录作品、作者或记录机构，以及页码、章节或段落位置。将原文和项目摘要分开，按作品的具体语境解释。
2. **用物史**收录有文献记载的具体用途，例如食物、香料、染料、茶饮或日常工艺。写清使用的植物部位、用途和出处。有同名花或近缘种时，明确来源指的是哪一种。
3. **发布前**核对来源能否支撑摘要，并确认植物对应关系。资料不足时标记「待补充」。画作、图版、园徽、单独的花语标签和仅描写活动的节日习俗不进入阅读栏。MinerU 摘录和译文在审核区保存，成为书页条目前也需要按以上标准裁定。

| 候选资料 | 裁定与依据 |
| --- | --- |
| 林逋《山园小梅》 | 收录为文学典故。第一首颔联可核对梅枝疏影和梅香的写法。 |
| 青梅调味、蓝铃花旧书装订、桂花为茶和糖果添香 | 收录为用物史。来源分别说明使用的是梅果、蓝铃花球茎、桂花雄花。 |
| 番红花书页的藏红花香料 | 收录为用物史。香料来自 *C. sativus* 的柱头，植物档案的代表种是 *C. vernus*。 |
| 梅花园徽和馆藏画作 | 从阅读栏撤下。出处主要说明标识设计或艺术表现。 |

## 结构参考

- 参考 Plantfolio 将来源数据与生成供界面使用的数据分开，并提供校验脚本的做法。[Plantfolio GitHub 仓库](https://github.com/Luminoid/plantfolio-common-plants)
- 参考 FloraaDB 将学名、俗名和来源记录分别建模的做法。[FloraaDB 数据字典](https://github.com/FloraaDB/houseplants-botanical-floradb/blob/main/DATA_DICTIONARY.md)

### 相关项目论文

| 论文 | 读哪里 | 对本项目有什么用 |
| --- | --- | --- |
| Borsch 等，2020，《World Flora Online》项目论文，[TAXON 原文](https://doi.org/10.1002/tax.12373) | 摘要和引言中的 *Taxonomic Backbone* 与 *Content* | 先用学名指清楚讨论的是哪种植物，再挂接描述、分布、图像和出处。书页用稳定代号关联这些材料，俗名用于搜索。例如「木犀」能找到桂花，学名字段保留 *Osmanthus fragrans*。 |
| Joly 等，2014，《Interactive plant identification based on social image data》，[IRD 论文摘要及 DOI](https://www.documentation.ird.fr/hor/PAR00012198) | 摘要中的 Pl@ntNet 照片识别和观察记录设计 | 一次观察可以包含花、叶等不同部位的照片。书页先写能观察到的特征，例如荷叶的叶柄位置和紫藤的下垂花序。 |
| Garcin 等，2021，《Pl@ntNet-300K》，[NeurIPS 论文](https://datasets-benchmarks-proceedings.neurips.cc/paper_files/paper/2021/hash/7e7757b1e12abcb736ab9a754ffb617a-Abstract-round2.html) | 摘要和物种分布图 | 论文的首版数据含 1,081 个物种和 306,146 张照片。部分类别外观相近，各类样本量差异也很大。今后扩展拍照识别时，可参考论文按类别核对样本量和容易混淆的类别，再用独立实拍照片评估。 |

这批书页用邱园数据库核对学名与科属，用大学推广资料核对可见特征和花期，并在文学栏标出原文位置。读完《桃花源记》对溪岸桃林的描写，可以回到植物档案查看普通桃的形态。

每条档案链接到实际参考的园艺机构、博物馆、原典或机构资料。书页的「原文摘录」保留出处里的措辞，「中文整理」由项目根据上下文撰写和核对。MinerU 用于扫描文字识别和版面、页码提取。应用直接读取已整理好的中文字段。文学记录中的「名字灵感」是项目从作品意象延伸出的取名提议。核对日期记录在文化条目里。

用物史来源示例。[故宫博物院](https://www.dpm.org.cn/explode/others/259793.html) · [英国国民信托](https://www.nationaltrust.org.uk/discover/nature/trees-plants/a-guide-to-bluebells-in-the-uk) · [Wellcome Collection](https://wellcomecollection.org/works/a6bjqw89)

## 花语原书核对档案

每张书页的标题下方展示一句中英花语。「花语出处」可展开查看书名、定位和适用范围。网页的短句是对所选寓意的转述。一种花在不同传统中的寓意可能不同。十九世纪花语书若只写通名或限定花色，条目保留这项说明。花语位于书页开头，文学典故与用物史仍按各自的收录标准整理。

以下是先前核对 Kate Greenaway《Language of Flowers》（1884）的档案，供追溯 OCR 页码。每条保留原书限定，例如红色郁金香，或矮秆和高秆向日葵。[馆藏目录](https://www.biodiversitylibrary.org/item/269449) · [公版扫描 PDF](https://archive.org/download/languageflowers00gree/languageflowers00gree.pdf)

| 花卉 | 印刷页 | PDF 页 | 原书所载 |
| --- | ---: | ---: | --- |
| 鸢尾 | 23 | 27 | 消息 |
| 雪滴花 | 39 | 43 | 希望 |
| 向日葵 | 39 | 43 | 矮秆为爱慕，高秆为傲慢 |
| 红色郁金香 | 41 | 45 | 爱的告白 |

本机将扫描件放在 `documents/sources/Greenaway-1884-Language-of-Flowers.pdf`。用下面的命令分别解析 PDF 第 27、43、45 页，再对照扫描件核对文字和花语的对应行。

```powershell
foreach ($page in 27, 43, 45) {
    .\.venv-mineru\Scripts\python.exe src\parse_document.py documents\sources\Greenaway-1884-Language-of-Flowers.pdf --tier basic --device cpu --page $page
}
```

## 与毕业设计大纲的关系

网页知识库是应用交付的一部分。模型路线依次为迁移学习基线及错误分析、蒸馏方法对照、C++ 并发性能实验、真实推理接入和毕业展示。MinerU 路线已完成本地解析验证，并可将解析记录登记到 SQLite。数据表、CRUD 接口和运行指令见 [数据库设计](database.md)。Qt 文献馆、知识自动提取和网页书页联动留待各自的实现阶段。
## 广谱植物图鉴

从识花候选点「打开植物详情」即可查看广谱植物。资料馆也可勾选「浏览广谱图鉴」，按中英文名、学名、科名或属名搜索。书页提供双语生物属性、外形特征、文学资料和按需加载的 iNaturalist 对照图。花笺可使用本轮上传的照片或已取得许可的对照图。没有可用照片时，生成排印版 PNG。

| SQLite 表 | 内容 |
| --- | --- |
| `taxon_profiles` | 名录中的稳定物种 ID、iNaturalist 编号、三种名称、科属、名录出处及植物资料采集状态 |
| `taxon_traits` | 按 `biological_traits` 和 `morphology` 存储逐字段双语值、出处和审核状态。已人工核对的字段在重采时优先保留 |
| `taxon_literary_records` | 语料命中词、原文、作品名、作者、所在章节或段落、网址及审核状态。物种、网址与定位共同确定一条记录 |

### 批量采集和重跑

植物资料脚本先用拉丁学名定位英文 Wikipedia 页面，再从物种正文抽取明确提及的属性。系统用术语表标准化双语字段，保留文章链接和采集状态。无法核对身份或提取事实的字段留空。页面结果按物种写入本机缓存，SQLite 每个物种单独提交。网络失败可重试，已完成条目在普通重跑中跳过。`--offline --refresh` 可用已缓存的页面复跑提取规则。[MediaWiki 查询接口](https://www.mediawiki.org/wiki/API:Query)

```powershell
python src/enrich_taxa_botany.py --limit 100
python src/enrich_taxa_botany.py --limit 100 --offline --refresh
```

文学脚本读取本地 JSON 原文语料，支持单篇出处或通过 `--source-url` 为整个语料文件指定出处。按中文名、英文名和明确登记的别名匹配原文。重名会跳过，匹配结果先进入待审队列。书页可以展开查看待审候选。已审核原文可用于花笺。没有直接审核记录时，可参阅同属或同科的馆藏作品并看到原资料对应的物种。[公开古诗词语料集](https://github.com/chinese-poetry/chinese-poetry)

```powershell
python src/match_taxa_literature.py data/raw/taxa-literature/shijing.json --aliases data/taxa/literary_aliases.json --source-url "https://github.com/chinese-poetry/chinese-poetry/blob/master/%E8%AF%97%E7%BB%8F/shijing.json"
python src/match_taxa_literature.py --review $speciesId $sourceUrl $locator approved
python src/sync_web_cards.py
```

审核前，从记录中取得物种 ID、原始网址和段落定位，分别填入上面的三个变量。

发布脚本从同一 SQLite 主库生成馆藏书页和广谱图鉴的网页数据。首批 100 个物种中，51 个获得两个板块的资料，19 个只获得其中一个板块，15 个未提取到可用字段，15 个采集请求仍待重试。《诗经》和一组宋词样本共生成 73 条待审候选，涉及 17 种植物。馆藏向 391 个广谱物种提供了标明实际出处的同属或同科文化延伸。

### 第二批植物资料与首批文学审核

首批采集超时的 15 个物种已逐一补充原产地和外形特征，其中 14 个有带地区或栽培条件的花期记录。大琴叶榕补录了隐头花序和室内栽培少见开花的说明，自然花期月份待核实。权威出处按字段保留，邱园的分布表用于区分原产和引入。来源已核对的字段会优先出现在对应的图鉴详情和馆藏书页。[植物资料批次](../data/taxa/reviewed_botany_02.json)

| 候选 | 本批结论 |
| --- | --- |
| 《关雎》的荇菜 | 通过，作为荇菜书页的古今名物关联。[原文](https://zh.wikisource.org/zh-hant/%E9%97%9C%E7%9D%A2) · [Flora of China](https://www.iplant.cn/foc/pdf/Menyanthaceae.pdf#page=2) |
| 柳永《望海潮》的荷花 | 通过，作为莲的文学阅读材料。[原文](https://zh.wikisource.org/zh-hant/%E6%9C%9B%E6%B5%B7%E6%BD%AE_%28%E6%9F%B3%E6%B0%B8%29) · [植物智](https://www.iplant.cn/info/%E8%8E%B2?t=r) |
| 《大东》的牵牛 | 驳回。诗句与织女、启明同写天象，所指为星名。[原文](https://zh.wikisource.org/zh-hant/%E8%A9%A9%E7%B6%93/%E5%A4%A7%E6%9D%B1) |
| 欧阳修《清平乐》的红萱草 | 原文与作者已核对，现代物种对应继续待审。[《欧阳文忠公文集》卷二百三十三](https://upload.wikimedia.org/wikipedia/commons/8/83/NLC511-023031404015721-26167_%E6%AD%90%E9%99%BD%E6%96%87%E5%BF%A0%E5%85%AC%E6%96%87%E9%9B%86_%E4%BA%94.pdf#page=166) |

```powershell
python src/import_reviewed_botany.py data/taxa/reviewed_botany_02.json
python src/match_taxa_literature.py --review-file data/taxa/literary_review_01.json
python src/sync_web_cards.py
```

批次审核保留初始语料条目的定位和单独核对过的版本。重新导入时，已经审核过的植物字段优先保留。从头构建知识库时，先导入诗词语料，再应用文学审核批次。[文学审核记录](../data/taxa/literary_review_01.json)

### 第三批资料、文化范围核查与网页分片

首批剩下的 15 份空档案已补齐。采集器先读英文词条，遇到缺失板块时尝试同一物种的中文植物学章节，也可采用有明确引文的 Wikidata 株高记录。请求携带项目名称及 GitHub 仓库地址，临时失败按指数退避，限流时遵循服务端的重试时间。自动采集为 6 个物种找到资料，随后用植物志、邱园、密苏里植物园等来源为 15 个物种补齐两类档案。[本批逐字段出处](../data/taxa/reviewed_botany_03.json)

| 覆盖项目 | 该批结束时 |
| --- | ---: |
| 同时具备生物属性和外形特征 | 81 |
| 具备其中一类 | 19 |
| 尚未开始采集 | 900 |
| 名录总数 | 1,000 |

文化资料按中国传统文化与西方文学、园艺史收录。文学导入按文化地区校验作者、作品和段落。中文匹配屏蔽排除词组内的命中，植物语境共现提高排序。英文 rose、violet、pink 一类歧义词需要邻近的植物或园艺词汇。

审核了现有 42 张书页、50 条公开文化记录及旧资料出处。绣球书页改用故宫博物院转引的清代《花镜》。蓝花楹书页和题句改用洛杉矶公共图书馆的南加州园艺史。清理了旧资料里四件日本艺术或日本植物志的关联。50 条公开文化记录中，中国来源 20 条、西方来源 30 条。[审核批次](../data/taxa/cultural_scope_01.json) · [故宫博物院绣球资料](https://www.dpm.org.cn/explode/others/257846.html) · [南加州蓝花楹园艺史](https://www.lapl.org/news-stories/articles/purple-splendor)

首批《全唐诗》5 个 JSON 文件生成 134 条待审候选，涉及 17 种植物。Project Gutenberg 精选 3 段英文原文，入库 2 条。Dickinson 的 violets 片段因缺少局部植物词汇被过滤。[西方语料清单](../data/taxa/gutenberg_literature_01.json) · [《全唐诗》](https://github.com/chinese-poetry/chinese-poetry/tree/master/%E5%85%A8%E5%94%90%E8%AF%97)

| 图鉴资源 | 分片前 | 分片后 |
| --- | ---: | ---: |
| 普通首页加载的图鉴数据 | 525,739 字节 | 0 字节 |
| 图鉴搜索需要预先加载的数据 | 525,739 字节 | 199,967 字节 |
| 上述搜索数据的 gzip 大小 | 74,013 字节 | 39,830 字节 |
| 加载索引后打开一个详情页 | 0 字节 | 1 个分片，大小中位数 9,497 字节 |

共 32 个详情分片。静态站以 HTTP 打开后可按需读取。直接使用 file:// 打开时，页面提示改用本机 Floralia 服务或 HTTP 静态服务。iNaturalist 对照图通过本机 Floralia 服务加载。

```powershell
python src/enrich_taxa_botany.py --limit 100 --retry-missing
python src/import_reviewed_botany.py data/taxa/reviewed_botany_03.json
python src/match_taxa_literature.py data/taxa/gutenberg_literature_01.json --aliases data/taxa/literary_aliases.json
python src/review_cultural_scope.py
python src/sync_web_cards.py
```

### 西方公版资料与批量审校

本轮采用凯特·格林纳威《Language of Flowers》的花语正向索引，及 C. E. Smith《Flowers Shown to the Children》的具名植物条目。按原书条目名称匹配并保留书名、作者和定位。歧义英文名仍需符合植物语境。新入库 56 条，每部书各 28 条。两部书共涉及 51 种植物。[Language of Flowers](https://www.gutenberg.org/ebooks/31591) · [Flowers Shown to the Children](https://www.gutenberg.org/ebooks/40040)

审校清单合并 134 条《全唐诗》和 56 条新增西方候选，按共现分从高到低排列。可按来源筛选或按植物、作者和作品搜索。点击原始出处核对后，勾选通过并下载 JSON。导入时会核对所选记录的审核状态。发布后，可在图鉴详情或相应馆藏书页点击「用这段生成花笺」。

```powershell
python src/prepare_gutenberg_botany.py data/raw/taxa-literature/gutenberg-31591.txt data/raw/taxa-literature/gutenberg-40040.txt data/raw/taxa-literature/gutenberg-plant-candidates.json
python src/match_taxa_literature.py data/raw/taxa-literature/gutenberg-plant-candidates.json --aliases data/taxa/literary_aliases.json
python src/review_taxa_queue.py export
python src/review_taxa_queue.py apply "$env:USERPROFILE/Downloads/floralia-literature-decisions.json" --publish
```

清单、语料下载和 SQLite 工作库由本机保存。公开网站使用 `js/data.js`、`js/taxa/index.json` 以及索引指向的详情分片。

### 2026-12-15 植物资料批次与发布记录

从名录第 101 项起采集两批，每批 100 种。双板块覆盖意味着生物属性与外形特征各至少有一项字段。单板块表示只有其中一个板块有资料。

| 名录范围 | 双板块 | 单板块 | 已采集但未提取到资料 | 未开始 |
| --- | ---: | ---: | ---: | ---: |
| 1–100 | 81 | 19 | 0 | 0 |
| 101–200 | 79 | 21 | 0 | 0 |
| 201–300 | 55 | 36 | 9 | 0 |
| 301–1,000 | 0 | 0 | 0 | 700 |
| 合计 | 215 | 76 | 9 | 700 |

第 101–200 项自动采集得到 74 份双板块档案和 21 份单板块档案。剩余 5 种逐项核对后补齐。第 201–300 项有 3 种遇到连接错误，重试后再按《Flora of China》和邱园资料补齐早开堇菜、鱼腥草和点地梅的花期、原产范围和辨识特征。9 份空档案留待查阅植物志。[本批核对字段与出处](../data/taxa/reviewed_botany_04.json)

```powershell
python src/enrich_taxa_botany.py --offset 100 --limit 100
python src/enrich_taxa_botany.py --offset 200 --limit 100
python src/import_reviewed_botany.py data/taxa/reviewed_botany_04.json
python src/sync_web_cards.py
```

本地发布生成 42 张馆藏书页、50 条公开文化记录、5 条已发布文献摘录和 1,000 条植物图鉴。广谱语料审核表共 265 条记录，其中待审 262 条、通过 2 条、驳回 1 条。本轮新增候选仍为待审。搜索索引为 200,235 字节，gzip 后约 40 KB。32 个详情分片的字节数中位数约为 13.3 KB，最大约为 20.1 KB。连续导出两次的文件校验值一致，索引与详情分片共覆盖全部 1,000 个物种。18 条旧文化记录仍有出处定位警告，之后可逐条补充具体页码或章节。

### 全量植物资料采集完成

截至 2026-12-15，1,000 个物种均完成首轮资料采集检查。接续运行前已完成第 301–1,000 项中的 272 种，本次从原有主库恢复其余 428 种。采集器按每批 100 种推进，保留 121 条人工核对字段，运行前后这批字段的校验值一致。

| 名录范围 | 双板块 | 单板块 | 已查但暂空 | 待采集 |
| --- | ---: | ---: | ---: | ---: |
| 1–300 | 215 | 76 | 9 | 0 |
| 301–400 | 54 | 29 | 17 | 0 |
| 401–500 | 49 | 19 | 32 | 0 |
| 501–600 | 42 | 25 | 33 | 0 |
| 601–700 | 69 | 27 | 4 | 0 |
| 701–800 | 64 | 33 | 3 | 0 |
| 801–900 | 70 | 23 | 7 | 0 |
| 901–1,000 | 61 | 35 | 4 | 0 |
| 合计 | 624 | 267 | 109 | 0 |

有资料的 891 个物种占名录的 89.1%。双板块表示生物属性与外形特征各有至少一项字段。109 份空档案的本轮来源未能提供可提取的植物字段。

`src/sync_web_cards.py` 已重新生成全量搜索索引和 32 个详情分片，1,000 个索引条目的覆盖状态与 SQLite 一致。搜索索引为 201,053 字节，gzip 后为 40,175 字节，单个详情分片最大为 31,666 字节。
