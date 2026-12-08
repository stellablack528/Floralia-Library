"""Calibrate routing on fresh field photos and evaluate it on two separate slices."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import torch

from bioclip_gallery import DEFAULT_ENCODER, DEFAULT_GALLERY, DEFAULT_INDEX, ReferenceGallery
from build_bioclip_index import evaluation_records, provenance, require_disjoint, validate, write_atomically
from floralia_model import EXPANDED_CHECKPOINT, ROOT, identify, load_model
from serve_floralia import DEFAULT_ROUTING, load_routing, reference_decision


HISTORICAL = ROOT / "data/raw/floralia-p1/locked-v2.json"
HISTORICAL_SHA256 = "8ebb660e4d4f88a7fb82ed267b628e29b78bd074b4a1fad67fe359d0bfb3756f"
HISTORICAL_SLUGS = {"cosmos": "cosmos-bipinnatus", "zinnia": "zinnia-elegans"}
GROUPS = ("bloom25", "gallery_extension", "out_of_scope_flower", "nonflower")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check_slices(paths, gallery_path):
    if digest(paths["历史回归"]) != HISTORICAL_SHA256:
        raise ValueError("147 张历史回归清单的 SHA-256 与锁定版本不符。")
    reference_rows = validate(gallery_path, [])
    references = defaultdict(set)
    for row in reference_rows:
        for field, value in provenance(row).items():
            references[field].add(value)
    slices = {}
    earlier = {}
    for label, path in paths.items():
        rows, ids = evaluation_records(path)
        require_disjoint(references, ids, context=f"Gallery vs {label}")
        for other, used in earlier.items():
            require_disjoint(ids, used, context=f"{label} vs {other}")
        slices[label] = rows
        earlier[label] = ids
    if len(slices["历史回归"]) != 147:
        raise ValueError("历史回归集必须恰好包含 147 张照片。")
    return slices, reference_rows


def check_prior_splits(slices, manifests):
    """Keep fresh slices isolated from archived training and model-selection inputs."""
    for path in manifests:
        assignments = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(assignments, dict) or not all(isinstance(rows, list) for rows in assignments.values()):
            raise ValueError(f"{path}: expected a Bloom split object containing lists.")
        previous = defaultdict(set)
        for rows in assignments.values():
            for row in rows:
                for field, value in provenance(row).items():
                    if value:
                        previous[field].add(value)
                if row.get("photo_id"):
                    previous["photo_id"].add(str(row["photo_id"]))
        for label in ("独立校准", "独立终验"):
            used = defaultdict(set)
            for row in slices[label]:
                for field, value in provenance(row).items():
                    used[field].add(value)
                if row.get("photo_id"):
                    used["photo_id"].add(str(row["photo_id"]))
            require_disjoint(used, previous, context=f"{label} vs {path}")
            if used["photo_id"] & previous["photo_id"]:
                raise ValueError(f"{label} vs {path}: reused iNaturalist photo ID.")


def check_index(gallery, reference_rows, bloom_keys):
    indexed = {row["path"]: (row["sha256"], row["page_slug"], provenance(row)) for row in gallery.rows}
    verified = {row["path"]: (row["sha256"], row["page_slug"], provenance(row)) for row in reference_rows}
    if indexed != verified:
        raise ValueError("BioCLIP 索引和已校验图库不一致，请先重建索引。")
    keys = {row["page_slug"] for row in gallery.rows}
    if None in keys or bloom_keys - keys:
        raise ValueError(f"图集缺少 Bloom 25 书页：{sorted(bloom_keys - keys)}")
    return keys


def score_slice(rows, root, model, classes, gallery, keys, *, historical=False, baseline=None):
    bloom_keys = {row["key"] for row in classes}
    scores = []
    for row in rows:
        key = row["key"]
        if historical:
            key = HISTORICAL_SLUGS.get(key, key)
        if key in bloom_keys:
            group = "bloom25"
        elif key in keys:
            group = "gallery_extension"
        elif row["group"] == "nonflower":
            group = "nonflower"
        else:
            group = "out_of_scope_flower"
        if not historical and group != row["group"]:
            raise ValueError(f"{row['path']}: manifest group {row['group']} conflicts with {group}.")
        raw = (root / row["path"]).read_bytes()
        if sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError(f"{row['path']}: photo changed after validation.")
        bloom = identify(raw, model, classes)["candidates"]
        query = gallery.encode_query(raw)
        candidates = gallery.search(query)
        scores.append({"key": key, "group": group, "bloom": bloom, "gallery": candidates,
                       "baseline": baseline.search(query) if baseline is not None else None})
    if not historical and {row["group"] for row in scores} != set(GROUPS):
        raise ValueError("每个评测切片必须同时有 Bloom 25、馆藏新增、花谱外花卉和非花样本。")
    return scores


def measure(rows, routing, *, gallery_field="gallery"):
    per_group = {group: Counter() for group in GROUPS}
    by_key = defaultdict(Counter)
    confusion = Counter()
    ambiguous_pairs = Counter()
    for row in rows:
        counters = per_group[row["group"]]
        counters["n"] += 1
        known = row["group"] in GROUPS[:2]
        kind = by_key[row["key"]]
        kind["n"] += 1
        top = row["bloom"][0]
        routed = top["score"] < routing["bloom_route_min"]
        if routed:
            counters["routed"] += 1
            candidates = row[gallery_field]
            result = reference_decision(candidates, routing)
            rejected = result["reference_rejected"]
            ambiguous = result["ambiguous_pair"]
            candidate = candidates[0]["page_slug"]
            if ambiguous:
                ambiguous_pairs[tuple(sorted((candidate, candidates[1]["page_slug"])))] += 1
            if known and candidate == row["key"]:
                counters["routed_top1"] += 1
        else:
            candidate = top["key"]
            rejected = ambiguous = False
        if rejected or ambiguous:
            counters["ambiguous" if ambiguous else "rejected"] += 1
        elif known and candidate == row["key"]:
            counters["correct"] += 1
            kind["correct"] += 1
            if routed:
                counters["recovered"] += 1
        else:
            counters["wrong"] += 1
            if known:
                kind["wrong"] += 1
                confusion[(row["key"], candidate)] += 1
            elif not routed:
                counters["high_bloom_oos"] += 1
    known_keys = sorted({row["key"] for row in rows if row["group"] in GROUPS[:2]})
    macro_correct = sum(by_key[key]["correct"] / by_key[key]["n"] for key in known_keys) / len(known_keys)
    macro_wrong = sum(by_key[key]["wrong"] / by_key[key]["n"] for key in known_keys) / len(known_keys)
    negatives = [per_group[group] for group in GROUPS[2:]]
    false_accepts = sum(group["wrong"] for group in negatives)
    return {"groups": per_group, "macro_correct": macro_correct, "macro_wrong": macro_wrong,
            "false_accepts": false_accepts, "false_accept_rate": false_accepts / sum(g["n"] for g in negatives),
            "confusion": confusion, "ambiguous_pairs": ambiguous_pairs}


def scan(calibration, current):
    grids = (
        sorted({.75, .80, .90, .95, .98, 1., current["bloom_route_min"]}),
        sorted({.40, .44, .46, .50, .52, .54, .56, .60, current["T_abs"]}),
        sorted({.00, .02, .03, .06, .08, current["T_margin"]}),
    )
    baseline = measure(calibration, current)
    best = (-float("inf"),)
    selected = current
    for values in product(*grids):
        config = dict(zip(("bloom_route_min", "T_abs", "T_margin"), values, strict=True))
        result = measure(calibration, config)
        if result["false_accepts"] > baseline["false_accepts"]:
            continue
        penalty = result["macro_wrong"] + result["false_accept_rate"]
        distance = sum(abs(config[k] - current[k]) for k in config)
        rank = (result["macro_correct"] - penalty, result["macro_correct"], -result["false_accepts"], -distance)
        if rank > best:
            best, selected = rank, config
    return selected, grids


def report(path, inputs, references, bloom_keys, current, selected, grids, results, *,
           has_baseline, benchmark, prior_splits):
    reference_counts = Counter(row["page_slug"] for row in references)
    lines = [
        "# BioCLIP 全花谱路由校准", "",
        f"索引覆盖 **{len(reference_counts)}** 个书页类别、**{len(references)}** 张参考图。参考图库与三个评测切片逐对检查摄影者、观测编号、标准化来源链接和实际文件 SHA-256，交集均为 0。",
        "历史清单固定为 147 张，仅作回归。原先记为范围外的波斯菊、百日草按此次全花谱索引归为馆藏新增，因此历史集没有剩余的花谱外开花样本。含多个物种的 Bloom 类别按书页的代表植物取样。",
        "Bloom 分数来自本机 Bloom 25 PyTorch 权重，BioCLIP 使用本机双尺度索引。浏览器 ONNX 的图像解码和预处理可能导致边界分数变化。以下为本机照片批次结果。", "",
        "## 选择规则", "",
        "只在独立校准集搜索三项门槛。候选组合在校准集上的花谱外误确认张数不得高于当前设置。"
        "对每种花等权计算确认正确率和确认错误率，最大化「等权确认正确率 − 等权确认错误率 − 花谱外误确认率」。同分优先确认正确率更高、误确认更少、离现值更近者。",
        "阈值锁定后分别计算独立终验集和历史结果。终验成绩不参与搜索。", "",
        f"- Bloom 转交扫描值 `{grids[0]}`",
        f"- BioCLIP 确认下限扫描值 `{grids[1]}`",
        f"- 易混分差扫描值 `{grids[2]}`",
        f"- 当前配置 `{json.dumps(current)}`",
        f"- 校准集推荐配置 `{json.dumps(selected)}`", "",
        "推荐值供对照。本次脚本不改写运行时配置。单类样本较少，分组比例仅代表本次实拍。", "",
        "## 结果", "",
        "「确认错」在花谱外行表示误确认。「转交首选中」包含易混提示和拒识中的首选正确样本，「转交确认中」仅统计最终确认正确。", "",
        "| 切片 | 门槛／索引 | 分组 | 图片 | 转交 | 转交首选中 | 转交确认中 | 确认对 | 确认错 | 易混 | 拒识 | 花谱外经 Bloom 直出 |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    if prior_splits:
        lines.insert(4, f"两个新切片还与 {len(prior_splits)} 份已归档的 Bloom 划分核对了可追溯的摄影者、观测、来源链接、照片 ID 和哈希，均无重叠。")
    for split, configs in results.items():
        for label, result in configs.items():
            for group, row in result["groups"].items():
                counts = " | ".join(str(row[key]) for key in
                                    ("n", "routed", "routed_top1", "recovered", "correct", "wrong",
                                     "ambiguous", "rejected", "high_bloom_oos"))
                lines.append(f"| {split} | {label} | {group} | {counts} |")
    lines.extend(("", "## 易混与误认", ""))
    for split, configs in results.items():
        result = configs["推荐"]
        pairs = "、".join(f"{a}／{b}（{n}）" for (a, b), n in result["ambiguous_pairs"].most_common(8)) or "无"
        errors = "、".join(f"{a} → {b}（{n}）" for (a, b), n in result["confusion"].most_common(8)) or "无"
        lines.extend((f"- {split}推荐配置下的易混提示为{pairs}。确认错误为{errors}。",))
    if has_baseline:
        lines.extend(("", "历史回归中的「旧图库」与全量索引使用同一套当前阈值与查询特征，便于观察扩库本身对低分转交找回的影响。"))
    lines.extend(("", "## 图库覆盖", "", "| 书页 | 对应参考物种 | 参考图 | 类别 |",
                  "| --- | --- | ---: | --- |"))
    representative = {row["page_slug"]: row for row in references}
    for key, row in representative.items():
        lines.append(f"| [{row['zh_name']}](../data/bioclip_gallery/{row['species_id']}/) | *{row['scientific_name']}* | "
                     f"{reference_counts[key]} | {'Bloom 25' if key in bloom_keys else '馆藏扩展'} |")
    lines.extend(("", "逐图摄影者、观测与许可记录见[图库清单](../data/bioclip_gallery/manifest.json)。"))
    if benchmark:
        lines.extend(("", "## CPU 查询基准", "", "```text",
                      benchmark.read_text(encoding="utf-8-sig").strip(), "```"))
    lines.extend(("", "## 实验输入", ""))
    for label, file in inputs.items():
        lines.append(f"- {label} · `{file.name}` · SHA-256 `{digest(file)}`")
    lines.extend(("", "独立清单与照片在本机 `data/raw/bioclip-routing/`，历史清单在 `data/raw/floralia-p1/`。"
                  "复跑时在相同 BioCLIP 环境运行以下命令，按所在电脑修改归档路径。", "", "```powershell"))
    options = ["--calibration data/raw/bioclip-routing/calibration.json",
               "--holdout data/raw/bioclip-routing/holdout.json"]
    if has_baseline:
        options.append("--baseline-index models/bioclip/pre-full-gallery/index.json")
    if benchmark:
        options.append("--benchmark-result data/raw/bioclip-routing/cpu-benchmark.txt")
    for archive in prior_splits:
        options.append(f'--bloom-splits "{archive.as_posix()}"')
    lines.extend(("python src/calibrate_routing.py " + " ".join(options), "```"))
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomically(path, ("\n".join(lines) + "\n").encode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calibration", type=Path, required=True)
    parser.add_argument("--holdout", type=Path, required=True)
    parser.add_argument("--historical", type=Path, default=HISTORICAL)
    parser.add_argument("--checkpoint", type=Path, default=EXPANDED_CHECKPOINT)
    parser.add_argument("--gallery", type=Path, default=DEFAULT_GALLERY)
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    parser.add_argument("--baseline-index", type=Path, help="Optional old JSON index for historical comparison")
    parser.add_argument("--encoder", type=Path, default=DEFAULT_ENCODER)
    parser.add_argument("--routing", type=Path, default=DEFAULT_ROUTING)
    parser.add_argument("--benchmark-result", type=Path)
    parser.add_argument("--bloom-splits", type=Path, action="append", default=[],
                        help="Archived train/validation/test split JSON for excluding earlier Bloom photos")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/routing_calibration.md")
    args = parser.parse_args()
    try:
        files = {"独立校准": args.calibration, "独立终验": args.holdout, "历史回归": args.historical}
        gallery_path = args.gallery.resolve()
        slices, reference_rows = check_slices(files, gallery_path)
        check_prior_splits(slices, args.bloom_splits)
        torch.set_num_threads(4)
        torch.set_num_interop_threads(1)
        model, classes = load_model(args.checkpoint)
        if len(classes) != 25:
            raise ValueError("需要 Bloom 25 分类权重。")
        gallery = ReferenceGallery(gallery_path, args.index, args.encoder)
        bloom_keys = {row["key"] for row in classes}
        coverage = check_index(gallery, reference_rows, bloom_keys)
        baseline = ReferenceGallery(gallery_path, args.baseline_index, args.encoder) if args.baseline_index else None
        if baseline is not None and (baseline.text_vectors is None or gallery.text_vectors is None):
            raise ValueError("旧图库对比需要两份都使用双尺度查询的索引。")
        gallery.prepare()
        current = load_routing(args.routing)
        calibration = score_slice(slices["独立校准"], args.calibration.parent, model, classes, gallery, coverage)
        selected, grids = scan(calibration, current)
        print(f"Thresholds locked using {len(calibration)} calibration photos: {json.dumps(selected)}", flush=True)
        holdout = score_slice(slices["独立终验"], args.holdout.parent, model, classes, gallery, coverage)
        print(f"Scored {len(holdout)} independent holdout photos.", flush=True)
        history = score_slice(slices["历史回归"], args.historical.parent, model, classes, gallery, coverage,
                              historical=True, baseline=baseline)
        print(f"Scored {len(history)} historical photos.", flush=True)
        results = {label: {"当前": measure(rows, current), "推荐": measure(rows, selected)}
                   for label, rows in (("独立校准", calibration), ("独立终验", holdout), ("历史回归", history))}
        inputs = {**files, "Bloom 25": args.checkpoint, "BioCLIP 索引元数据": args.index, "当前路由": args.routing}
        inputs.update({f"归档划分 · {path.parent.name}": path for path in args.bloom_splits})
        if baseline is not None:
            results["历史回归"]["当前／旧图库"] = measure(history, current, gallery_field="baseline")
            inputs["旧索引元数据"] = args.baseline_index
        report(args.output, inputs, reference_rows, bloom_keys, current, selected, grids, results,
               has_baseline=baseline is not None, benchmark=args.benchmark_result, prior_splits=args.bloom_splits)
        print(f"Report written: {args.output}")
    except (OSError, ValueError, KeyError, RuntimeError, ImportError) as exc:
        parser.exit(1, f"Routing calibration failed: {exc}\n")


if __name__ == "__main__":
    main()
