# BioCLIP 全花谱路由校准

索引覆盖 **42** 个书页类别、**130** 张参考图。参考图库与三个评测切片逐对检查摄影者、观测编号、标准化来源链接和实际文件 SHA-256，交集均为 0。
历史清单固定为 147 张，仅作回归。原先记为范围外的波斯菊、百日草按此次全花谱索引归为馆藏新增，因此历史集没有剩余的花谱外开花样本。含多个物种的 Bloom 类别按书页的代表植物取样。
两个新切片还与 3 份已归档的 Bloom 划分核对了可追溯的摄影者、观测、来源链接、照片 ID 和哈希，均无重叠。
Bloom 分数来自本机 Bloom 25 PyTorch 权重，BioCLIP 使用本机双尺度索引。浏览器 ONNX 的图像解码和预处理可能导致边界分数变化。以下为本机照片批次结果。

## 选择规则

只在独立校准集搜索三项门槛。候选组合在校准集上的花谱外误确认张数不得高于当前设置。对每种花等权计算确认正确率和确认错误率，最大化「等权确认正确率 − 等权确认错误率 − 花谱外误确认率」。同分优先确认正确率更高、误确认更少、离现值更近者。
阈值锁定后分别计算独立终验集和历史结果。终验成绩不参与搜索。

- Bloom 转交扫描值 `[0.75, 0.8, 0.85, 0.9, 0.95, 0.98, 1.0]`
- BioCLIP 确认下限扫描值 `[0.4, 0.44, 0.46, 0.48, 0.5, 0.52, 0.54, 0.56, 0.6]`
- 易混分差扫描值 `[0.0, 0.02, 0.03, 0.045, 0.06, 0.08]`
- 当前配置 `{"bloom_route_min": 0.85, "T_abs": 0.48, "T_margin": 0.045}`
- 校准集推荐配置 `{"bloom_route_min": 0.98, "T_abs": 0.48, "T_margin": 0.08}`

推荐值供对照。本次脚本不改写运行时配置。单类样本较少，分组比例仅代表本次实拍。

## 结果

「确认错」在花谱外行表示误确认。「转交首选中」包含易混提示和拒识中的首选正确样本，「转交确认中」仅统计最终确认正确。

| 切片 | 门槛／索引 | 分组 | 图片 | 转交 | 转交首选中 | 转交确认中 | 确认对 | 确认错 | 易混 | 拒识 | 花谱外经 Bloom 直出 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 独立校准 | 当前 | bloom25 | 46 | 26 | 25 | 19 | 36 | 3 | 4 | 3 | 0 |
| 独立校准 | 当前 | gallery_extension | 30 | 25 | 23 | 23 | 23 | 6 | 0 | 1 | 0 |
| 独立校准 | 当前 | out_of_scope_flower | 8 | 8 | 0 | 0 | 0 | 2 | 5 | 1 | 0 |
| 独立校准 | 当前 | nonflower | 8 | 6 | 0 | 0 | 0 | 2 | 0 | 6 | 2 |
| 独立校准 | 推荐 | bloom25 | 46 | 36 | 35 | 24 | 34 | 0 | 8 | 4 | 0 |
| 独立校准 | 推荐 | gallery_extension | 30 | 29 | 27 | 24 | 24 | 2 | 3 | 1 | 0 |
| 独立校准 | 推荐 | out_of_scope_flower | 8 | 8 | 0 | 0 | 0 | 0 | 7 | 1 | 0 |
| 独立校准 | 推荐 | nonflower | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 8 | 0 |
| 独立终验 | 当前 | bloom25 | 46 | 27 | 27 | 25 | 42 | 2 | 1 | 1 | 0 |
| 独立终验 | 当前 | gallery_extension | 30 | 25 | 24 | 21 | 21 | 5 | 2 | 2 | 0 |
| 独立终验 | 当前 | out_of_scope_flower | 8 | 7 | 0 | 0 | 0 | 2 | 2 | 4 | 1 |
| 独立终验 | 当前 | nonflower | 8 | 7 | 0 | 0 | 0 | 1 | 0 | 7 | 1 |
| 独立终验 | 推荐 | bloom25 | 46 | 38 | 38 | 31 | 38 | 1 | 6 | 1 | 0 |
| 独立终验 | 推荐 | gallery_extension | 30 | 29 | 26 | 21 | 21 | 1 | 6 | 2 | 0 |
| 独立终验 | 推荐 | out_of_scope_flower | 8 | 8 | 0 | 0 | 0 | 1 | 3 | 4 | 0 |
| 独立终验 | 推荐 | nonflower | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 8 | 0 |
| 历史回归 | 当前 | bloom25 | 85 | 24 | 15 | 13 | 73 | 3 | 7 | 2 | 0 |
| 历史回归 | 当前 | gallery_extension | 44 | 36 | 29 | 23 | 23 | 10 | 11 | 0 | 0 |
| 历史回归 | 当前 | out_of_scope_flower | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 历史回归 | 当前 | nonflower | 18 | 18 | 0 | 0 | 0 | 0 | 0 | 18 | 0 |
| 历史回归 | 推荐 | bloom25 | 85 | 49 | 40 | 30 | 66 | 1 | 16 | 2 | 0 |
| 历史回归 | 推荐 | gallery_extension | 44 | 43 | 32 | 18 | 18 | 1 | 25 | 0 | 0 |
| 历史回归 | 推荐 | out_of_scope_flower | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 历史回归 | 推荐 | nonflower | 18 | 18 | 0 | 0 | 0 | 0 | 0 | 18 | 0 |
| 历史回归 | 当前／旧图库 | bloom25 | 85 | 24 | 0 | 0 | 60 | 9 | 1 | 15 | 0 |
| 历史回归 | 当前／旧图库 | gallery_extension | 44 | 36 | 8 | 7 | 7 | 17 | 6 | 14 | 0 |
| 历史回归 | 当前／旧图库 | out_of_scope_flower | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 历史回归 | 当前／旧图库 | nonflower | 18 | 18 | 0 | 0 | 0 | 0 | 0 | 18 | 0 |

## 易混与误认

- 独立校准推荐配置下的易混提示为peach-blossom／plum-blossom（2）、cosmos-bipinnatus／zinnia-elegans（2）、bluebell／hydrangea（2）、catharanthus-roseus／mirabilis-jalapa（2）、china-rose／tree-peony（1）、fritillary／snowdrop（1）、camellia／lagerstroemia-indica（1）、bluebell／wisteria（1）。确认错误为china-rose → mirabilis-jalapa（1）、lagerstroemia-indica → peach-blossom（1）。
- 独立终验推荐配置下的易混提示为jacaranda-mimosifolia／wisteria（3）、catharanthus-roseus／mirabilis-jalapa（2）、coltsfoot／dandelion（1）、camellia／china-rose（1）、hydrangea／jacaranda-mimosifolia（1）、china-rose／tree-peony（1）、lily-of-the-valley／osmanthus（1）、fritillary／tulip（1）。确认错误为daffodil → tulip（1）、lonicera-japonica → osmanthus（1）。
- 历史回归推荐配置下的易混提示为camellia／gardenia（5）、arabian-jasmine／gardenia（3）、catharanthus-roseus／gardenia（3）、mirabilis-jalapa／osmanthus（3）、peach-blossom／plum-blossom（3）、lotus／mirabilis-jalapa（2）、lagerstroemia-indica／mirabilis-jalapa（2）、ivy-leaved-morning-glory／mirabilis-jalapa（2）。确认错误为gardenia → osmanthus（1）、peach-blossom → mirabilis-jalapa（1）。

历史回归中的「旧图库」与全量索引使用同一套当前阈值与查询特征，便于观察扩库本身对低分转交找回的影响。

## 图库覆盖

| 书页 | 对应参考物种 | 参考图 | 类别 |
| --- | --- | ---: | --- |
| [波斯菊](../data/bioclip_gallery/cosmos-bipinnatus/) | *Cosmos bipinnatus* | 5 | 馆藏扩展 |
| [百日草](../data/bioclip_gallery/zinnia-elegans/) | *Zinnia elegans* | 5 | 馆藏扩展 |
| [金鱼草](../data/bioclip_gallery/antirrhinum-majus/) | *Antirrhinum majus* | 3 | 馆藏扩展 |
| [长春花](../data/bioclip_gallery/catharanthus-roseus/) | *Catharanthus roseus* | 3 | 馆藏扩展 |
| [木槿](../data/bioclip_gallery/hibiscus-syriacus/) | *Hibiscus syriacus* | 3 | 馆藏扩展 |
| [凤仙花](../data/bioclip_gallery/impatiens-balsamina/) | *Impatiens balsamina* | 3 | 馆藏扩展 |
| [蓝花楹](../data/bioclip_gallery/jacaranda-mimosifolia/) | *Jacaranda mimosifolia* | 3 | 馆藏扩展 |
| [紫薇](../data/bioclip_gallery/lagerstroemia-indica/) | *Lagerstroemia indica* | 3 | 馆藏扩展 |
| [忍冬（金银花）](../data/bioclip_gallery/lonicera-japonica/) | *Lonicera japonica* | 3 | 馆藏扩展 |
| [石蒜](../data/bioclip_gallery/lycoris-radiata/) | *Lycoris radiata* | 3 | 馆藏扩展 |
| [紫茉莉](../data/bioclip_gallery/mirabilis-jalapa/) | *Mirabilis jalapa* | 3 | 馆藏扩展 |
| [旱金莲](../data/bioclip_gallery/tropaeolum-majus/) | *Tropaeolum majus* | 3 | 馆藏扩展 |
| [黄水仙](../data/bioclip_gallery/daffodil/) | *Narcissus pseudonarcissus* | 3 | Bloom 25 |
| [雪滴花](../data/bioclip_gallery/snowdrop/) | *Galanthus nivalis* | 3 | Bloom 25 |
| [铃兰](../data/bioclip_gallery/lily-of-the-valley/) | *Convallaria majalis* | 3 | Bloom 25 |
| [蓝铃花](../data/bioclip_gallery/bluebell/) | *Hyacinthoides non-scripta* | 3 | Bloom 25 |
| [番红花](../data/bioclip_gallery/crocus/) | *Crocus vernus* | 3 | Bloom 25 |
| [鸢尾](../data/bioclip_gallery/iris/) | *Iris × germanica* | 3 | Bloom 25 |
| [虎皮百合](../data/bioclip_gallery/tiger-lily/) | *Lilium lancifolium* | 3 | Bloom 25 |
| [郁金香](../data/bioclip_gallery/tulip/) | *Tulipa gesneriana* | 3 | Bloom 25 |
| [贝母花](../data/bioclip_gallery/fritillary/) | *Fritillaria meleagris* | 3 | Bloom 25 |
| [向日葵](../data/bioclip_gallery/sunflower/) | *Helianthus annuus* | 3 | Bloom 25 |
| [雏菊](../data/bioclip_gallery/daisy/) | *Bellis perennis* | 3 | Bloom 25 |
| [款冬](../data/bioclip_gallery/coltsfoot/) | *Tussilago farfara* | 3 | Bloom 25 |
| [蒲公英](../data/bioclip_gallery/dandelion/) | *Taraxacum officinale* | 3 | Bloom 25 |
| [黄花九轮草](../data/bioclip_gallery/cowslip/) | *Primula veris* | 3 | Bloom 25 |
| [毛茛](../data/bioclip_gallery/buttercup/) | *Ranunculus acris* | 3 | Bloom 25 |
| [银莲花](../data/bioclip_gallery/windflower/) | *Anemonoides nemorosa* | 3 | Bloom 25 |
| [三色堇](../data/bioclip_gallery/pansy/) | *Viola × wittrockiana* | 3 | Bloom 25 |
| [山茶花](../data/bioclip_gallery/camellia/) | *Camellia japonica* | 3 | Bloom 25 |
| [绣球花](../data/bioclip_gallery/hydrangea/) | *Hydrangea macrophylla* | 3 | Bloom 25 |
| [梅花](../data/bioclip_gallery/plum-blossom/) | *Prunus mume* | 3 | Bloom 25 |
| [桃花](../data/bioclip_gallery/peach-blossom/) | *Prunus persica* | 3 | Bloom 25 |
| [荷花](../data/bioclip_gallery/lotus/) | *Nelumbo nucifera* | 3 | Bloom 25 |
| [桂花](../data/bioclip_gallery/osmanthus/) | *Osmanthus fragrans* | 3 | Bloom 25 |
| [牡丹](../data/bioclip_gallery/tree-peony/) | *Paeonia × suffruticosa* | 3 | Bloom 25 |
| [紫藤](../data/bioclip_gallery/wisteria/) | *Wisteria sinensis* | 3 | Bloom 25 |
| [月季](../data/bioclip_gallery/china-rose/) | *Rosa chinensis* | 3 | 馆藏扩展 |
| [菊花](../data/bioclip_gallery/florist-chrysanthemum/) | *Chrysanthemum × morifolium* | 3 | 馆藏扩展 |
| [茉莉](../data/bioclip_gallery/arabian-jasmine/) | *Jasminum sambac* | 3 | 馆藏扩展 |
| [栀子](../data/bioclip_gallery/gardenia/) | *Gardenia jasminoides* | 3 | 馆藏扩展 |
| [牵牛](../data/bioclip_gallery/ivy-leaved-morning-glory/) | *Ipomoea nil* | 3 | 馆藏扩展 |

逐图摄影者、观测与许可记录见[图库清单](../data/bioclip_gallery/manifest.json)。

## CPU 查询基准

```text
CPU: 12th Gen Intel(R) Core(TM) i5-12500H
dual-scale image + text; openvino-fp32; CPU threads: 4; references: 130; runs: 30
Decode + encode: median 356.459 ms, P95 405.498 ms
Similarity + ranking: median 0.315 ms, P95 0.374 ms
Total: median 356.806 ms, P95 405.809 ms
Top 3: Convallaria majalis (0.661), Mirabilis jalapa (0.492), Impatiens balsamina (0.462)
```

## 实验输入

- 独立校准 · `calibration.json` · SHA-256 `eac5ef35e511b3a6942f09d3068d1a76c124df8467490bc890bfdcdc4b2bd651`
- 独立终验 · `holdout.json` · SHA-256 `7643f9430b5cdce51b8b030b59555a27c5af12e83e3c3f376f5fa08485cbb992`
- 历史回归 · `locked-v2.json` · SHA-256 `8ebb660e4d4f88a7fb82ed267b628e29b78bd074b4a1fad67fe359d0bfb3756f`
- Bloom 25 · `best.pt` · SHA-256 `fbe1a0d98216c595ace1ec760fce78d31f9649f1a10d4ee7c0f90b944f308fbd`
- BioCLIP 索引元数据 · `index.json` · SHA-256 `f9c5a243fe9c29c5ba8e6eaddb2c3d69d2cdf2fde923b58670843781613b8185`
- 当前路由 · `routing.json` · SHA-256 `761f7a8a6f02afd3b039d4aa4a2ced789ebbb22cbe353b53ddac54e1a2d1c8d2`
- 归档划分 · floralia-bloom25 · `splits.json` · SHA-256 `6cf24039089a488379f32d7d1c68f79844e2fc06b09930a937b13588d20ffad9`
- 归档划分 · floralia-bloom25-targeted · `splits.json` · SHA-256 `9c5500f189a87329656e30858b9199875dcab95383d57612cc093d80f1ee9ec6`
- 归档划分 · floralia-bloom30-reviewed · `splits.json` · SHA-256 `050dd609cecb7e231eb2c132408c10400ce23b0950593d716765701e33a70bcd`
- 旧索引元数据 · `index.json` · SHA-256 `0ba15f1352384550de3f0fbe9abba3c8d8783670ff99fd813dbace161a183b32`

独立清单与照片在本机 `data/raw/bioclip-routing/`，历史清单在 `data/raw/floralia-p1/`。复跑时在相同 BioCLIP 环境运行以下命令，按所在电脑修改归档路径。

```powershell
python src/calibrate_routing.py --calibration data/raw/bioclip-routing/calibration.json --holdout data/raw/bioclip-routing/holdout.json --baseline-index models/bioclip/pre-full-gallery/index.json --benchmark-result data/raw/bioclip-routing/cpu-benchmark.txt --bloom-splits "D:/Projects/flower-and-folio/models/experiments/floralia-bloom25/splits.json" --bloom-splits "models/experiments/floralia-bloom25-targeted/splits.json" --bloom-splits "models/experiments/floralia-bloom30-reviewed/splits.json"
```
