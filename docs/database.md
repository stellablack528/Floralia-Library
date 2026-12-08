# Floralia SQLite 数据库

数据库文件为 `data/knowledge/floralia.sqlite3`。版本 4 将 42 张双语书页及历史审核库合入主库。已有记录保留，摘录的 `verified` 状态迁移为 `approved`，译文沿用原来的独立审核状态。运行库放在 Git 忽略目录，后续录入和人工修改随本地库保存。依赖 Python 3.12 自带的 `sqlite3`，新建连接开启外键检查，库启用 WAL。[SQLite 外键](https://sqlite.org/foreignkeys.html) · [WAL](https://sqlite.org/wal.html)

## 表名和关系

| 表 | 主键 | 用途 |
| --- | --- | --- |
| `flower_classes` | `class_key`，`class_id` 唯一 | 保留 Flower17 的 0–16 和 Bloom 25 的 17–24，追加 Bloom 30 的 25–29。 |
| `botanical_profiles` | `class_key` | 每类一份代表植物档案，含科属、特征、生境、花期和适用范围。 |
| `folio_details` | `class_key` | 书页顺序、可空的模型类别号、英文植物档案、配图和花语。 |
| `sources` | `source_id` | 网页出处登记，URL 唯一。 |
| `botanical_sources` | `class_key` + `source_id` | 一份植物档案可以引用多个出处。 |
| `cultural_entries` | `entry_id` | 文化记录、来源定位、原文与整理摘要和英译。没有书页顺序的旧记录留存于库内。 |
| `documents` | `document_id`，`sha256` 唯一 | 文献原名、路径、题名、作者、出版年和来源 URL。 |
| `document_parses` | `parse_id` | 一份文献可以多次解析，分别保存时间、MinerU 版本、档位和结果目录。 |
| `document_pages` | `parse_id` + `page_number` | 一次解析找到的原文页码。由 MinerU 的 `page_idx` 加一得到，可保留跳页。 |
| `document_evidence` | `evidence_id` | 类别、解析记录和页码关联到原文摘录及整理内容，保留出处和审核状态。 |
| `evidence_translations` | `evidence_id` | 每条摘录的简体中文译文、原文快照、模型和译文审核状态。 |

## 增删改查

从 Python 模块 `src/knowledge_store.py` 开启一次连接。`open_store()` 在正常退出时提交，同一作用域抛出异常时回滚。

| 操作 | 调用方式 |
| --- | --- |
| 增加 | `add(table, **fields)` 返回记录 ID。`import_mineru(folder)` 一次登记文献、解析和页码。 |
| 查询 | `get(table, id)` 查单条，`flower(class_key)` 查整张书页，`list_flowers(query)` 和 `list_documents(query)` 搜索，`parses(document_id)` 查解析记录，`evidence(class_key, review_status)` 查待审核资料。 |
| 修改 | `update(table, id, **fields)` 改正文或元数据。`set_botanical_sources(class_key, source_ids)` 更新植物出处关联。 |
| 删除 | `delete(table, id)` 删除条目。文献记录删除时，其解析、页码和证据一并移除，磁盘原件和解析文件由文献管理界面另行处理。 |

CRUD 支持表为 `botanical_profiles`、`sources`、`cultural_entries`、`documents` 和 `document_evidence`。Flower17 类别编号由初始化数据固定，解析与页码由导入入口管理。已被档案或文化条目引用的出处受外键保护。代表植物特征写入 `traits_json` 时使用 JSON 字符串数组，读取整张书页时返回 `traits` 数组。

文献登记按原件 SHA-256 去重，同一次解析重复导入返回相同 ID。录入证据需要摘录、整理内容和本次解析中存在的页码，状态默认 `pending`。证据内容修改后默认回到待审状态。通过审核时校验作品名、页码以及 `original_quote` 或 `editorial_summary` 标识。书页发布只使用 `approved` 的来源材料。

## Windows 运行方式

项目根目录执行这些命令，作为例如 Qt 用 QProcess 调用时的约定，成功输出为 UTF-8 JSON。

~~~powershell
.\.venv\Scripts\python.exe src\knowledge_store.py init
.\.venv\Scripts\python.exe src\knowledge_store.py flower snowdrop
.\.venv\Scripts\python.exe src\knowledge_store.py documents
.\.venv\Scripts\python.exe src\knowledge_store.py import-mineru "某次解析输出的完整目录"
~~~

`init` 初始化或升级主库。若旧审核库仍位于默认预览路径，初始化时会自动合流。也可以手动指定来源，重复执行会复用已经合流的数据。

~~~powershell
python src/migrate_unified_db.py --preview-db data/knowledge/p1-p2-preview/review.sqlite3
python src/sync_web_cards.py
~~~

本机书页可以保存审核决定并通过 `POST /api/admin/publish` 重新生成网页数据。审核按打开时读到的证据版本保存，证据若已变更需要重新核对。[发布步骤](knowledge.md#发布已审核的文献摘录)

## 雪滴花样例

Jane Loudon（1841）的《The Ladies’ Flower-Garden of Ornamental Bulbous Plants》在印刷第 180 页讨论普通雪滴花（*Galanthus nivalis*）；馆藏 PDF 对应第 20 页。演示从该页录入两条原文陈述，初始状态为一条已审核、一条待审核。 [查看馆藏 PDF 第 20 页](https://dafflibrary.org/wp-content/uploads/Narcissus-The-ladies-flower-garden-of-oramental-bulbous-plants-Mrs.-Loudon-1841.pdf#page=20)

在 D 盘项目根目录可用 MinerU Basic 复现扫描页的文字提取。

~~~powershell
.\.venv-mineru\Scripts\python.exe src\parse_document.py documents\sources\Loudon-1841-Narcissus-and-Snowdrop.pdf --tier basic --device cpu --page 20
~~~
