# BioCLIP 参考图库

`manifest.json` 记录物种和照片，照片存放在 `<species_id>/`，使用 JPG、PNG 或 WebP。同一物种提供 3–5 张不同摄影者的实拍照，至少覆盖两个视角和两种光照。照片应能看清目标物种，人工对照来源物种记录后填写视角和光照。

当前收录 42 个书页类别及 130 张参考照。新增 Bloom 25 的全部 25 个类别，以及月季、菊花、茉莉、栀子和牵牛。Bloom 的宽泛类别使用书页对应的一个代表物种建索引。新增图片逐张保留摄影者及 CC0、CC BY 或 CC BY-SA 许可记录。[覆盖与校准记录](../../docs/routing_calibration.md)

| 字段 | 填写方式 |
| --- | --- |
| `species_id`、`zh_name`、`scientific_name` | 稳定的物种目录名、中文名、拉丁学名。目录名仅用小写英文字母、数字和连字符。 |
| `ref_images`、`image_credits` | 路径相对于本目录。每张照片在 `image_credits` 中都有对应条目。 |
| `credit`、`photographer_id` | 署名文字和稳定的摄影者标识。同一摄影者的照片使用相同 ID。 |
| `source_url`、`source_id` | HTTPS 来源页和稳定的观测记录标识，例如 `inaturalist:observation:15479664`。 |
| `license`、`license_url`、`photo_url` | 图片各自的许可与链接。新增图片另记照片原页。 |
| `view`、`lighting` | `front` 正面、`side` 侧面、`cluster` 花序、`whole-plant` 整株。光照为 `direct` 直射光或 `diffuse` 散射光。 |
| `en_name`、`page_slug` | 英文候选名和关联书页。尚无完整书页时将 `page_slug` 设为 `null`。 |

只做数据校验可加 `--validate-only`。有评测清单时，建库对每份清单传入一次 `--evaluation-manifest <路径>`。清单可以是 JSON 数组或包含 `photos` 数组的对象，每张评测图应包含相对于清单的图片路径、来源链接、`source_id`、`photographer_id` 和 `sha256`。已有 iNaturalist 清单可用 `source` 和 `observer_id` 补齐观测及摄影者编号。校验会重新读取实际图片核对哈希，并拦截相同摄影者、观测来源或图片哈希。摄影者在不同站点使用不同账号时，需要人工核对身份。

```powershell
python src/build_bioclip_index.py --evaluation-manifest data/raw/floralia-p1/locked-v2.json
```

索引写入本机 `models/bioclip/`。`index.json` 记录编码器校验值、矩阵文件名与 SHA-256、按矩阵行排列的照片元数据，以及文本原型对应的 `text_species` 顺序。带摘要的 `.npz` 文件保存逐图的 `vectors` 与逐物种的 `text_vectors`，两者都是 L2 归一化后的 512 维 `float32` 特征。文本提示词同时用拉丁学名和 `en_name`。重新建库后重启本机服务。每张照片的许可见图库清单。[参考图库清单](manifest.json)
