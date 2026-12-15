# 广谱植物名录

`common_plants.json` 收录 1,000 种被子植物，用于 BioCLIP 的零样本文本检索。每个条目代表 iNaturalist 中的一个物种。更新名录后，运行 `python src/build_taxa_text_index.py` 并重启本机识花服务。

| 字段 | 含义 |
| --- | --- |
| `species_id`、`taxon_id` | `inat-<物种编号>` 和原始 iNaturalist 编号 |
| `zh_name`、`en_name`、`latin_name` | 中英文俗名与拉丁学名 |
| `family`、`genus` | 对应科名和属名，依据物种条目的分类祖先 |
| `source` | 原始物种条目 |
| `selection` | 入选来源。全球研究级观察 400 种、中国研究级观察 380 种、栽培观察 180 种、常见观赏或室内植物补选 40 种 |
| `zh_source` | 中文俗名来源。无 iNaturalist 中文名的补选种使用项目整理名 |

候选优先按照相应观察切片的记录数量纳入。名录使用 iNaturalist 物种层级，去除重复编号与重复学名，保留可追溯的科属和双语名称。部分非花形态可显著的室内植物也收录在内。观察频次、覆盖规模与模型实际可辨认程度需要分别判断。[iNaturalist API](https://api.inaturalist.org/v1/docs/)
