## Floralia Library v1.0.0-beta.2

本次预发布新增 Floralia Botany 离线植物知识库。支持按中英文名、拉丁学名、科属对 1,000 个图鉴条目做精确或模糊查询，并查看 42 张馆藏书页中的中国与西方文化条目及出处。

从 Assets 下载 `floralia-botany.zip` 并解压。用 Python 3.10 或更新版本运行：

```sh
python scripts/query.py "梅花" --lang zh --limit 3 --json
```

查询只用 Python 标准库，数据随包提供。它面向文字查阅。识花、回放和浏览器试用详见仓库 README。附件附带 `SHA256SUMS.txt` 供校验。

### English

This prerelease adds a standalone offline lookup for 1,000 atlas entries and 42 curated bilingual folios. Search by Chinese, English or scientific name, family, or genus. Results include cited Chinese and Western cultural notes where available. Extract `floralia-botany.zip` and run the query script with Python 3.10 or later.
