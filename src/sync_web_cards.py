"""Publish the approved SQLite catalog as deterministic JavaScript for the static site."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

from flower_catalog import catalog
from culture_scope import REGIONS, outside_scope
from knowledge_store import DEFAULT_DB, PROVENANCE_TYPES, ROOT, SCHEMA_VERSION, KnowledgeStore, validate_evidence_citation
from taxon_knowledge import GROUPS

DEFAULT_INDEX = ROOT / "models/bioclip/index.json"
GALLERY_MANIFEST = ROOT / "data/bioclip_gallery/manifest.json"
DEFAULT_OUTPUT = ROOT / "js/data.js"
TAXA_BUCKETS = 32
TAXA_INDEX_FIELDS = ("species_id", "zh_name", "en_name", "latin_name", "family", "genus", "page_slug", "botany_status")
PREFIX = """/* Generated from SQLite. To publish, run src/sync_web_cards.py. */
window.FF = window.FF || {};
FF.data = { flowers: """
SUFFIX = """ };
FF.data.byKey = function (key) {
  return this.flowers.find(f => f.key === key) || null;
};
"""


class CatalogValidationError(ValueError):
    pass


def require_text(record, fields, context):
    for name in fields:
        if not isinstance(record.get(name), str) or not record[name].strip():
            raise CatalogValidationError(f"{context}: 缺少 {name}")


def require_source(url, context):
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        raise CatalogValidationError(f"{context}: 来源网址无效")


def export_culture(record, context):
    citation = ("kind", "theme", "creator", "title", "publisher", "url", "locator")
    require_text(record, (*citation, "scope", "checked_on", "summary"), context)
    require_source(record["url"], context)
    provenance = record["provenance_type"]
    if record["culture_region"] not in REGIONS or outside_scope(*(record.get(name) for name in (
            "title", "creator", "theme", "summary", "scope", "excerpt"))):
        raise CatalogValidationError(f"{context}: 文化出处超出收录范围")
    if provenance not in PROVENANCE_TYPES or (provenance == "original_quote" and not (record["excerpt"] or "").strip()):
        raise CatalogValidationError(f"{context}: 原文及出处类型不匹配")
    translation = json.loads(record["translation_json"] or "null")
    if (not isinstance(translation, list) or not 3 <= len(translation) <= 5
            or any(not isinstance(text, str) or not text.strip() for text in translation)):
        raise CatalogValidationError(f"{context}: 缺少对应的英文文化记录")
    return ({**{name: record[name] for name in citation}, "our_summary": record["summary"],
             "scope": record["scope"], "checked_on": record["checked_on"],
             **{name: record[name] for name in ("excerpt", "excerpt_language") if record[name]},
             "provenance_type": provenance, "location_verified": record["location_verified"],
             "culture_region": record["culture_region"]}, translation)


def export_evidence(record):
    validate_evidence_citation(record)
    if outside_scope(*(record.get(name) for name in ("title", "author", "topic", "excerpt", "content"))):
        raise CatalogValidationError(f"摘录 {record['evidence_id']} · 文化出处超出收录范围")
    fields = ("topic", "excerpt", "content", "title", "page_number", "provenance_type", "author",
              "source_url", "publication_year", "translation")
    if record["source_url"]:
        require_source(record["source_url"], f"摘录 {record['evidence_id']}")
    return {name: record[name] for name in fields if record.get(name) is not None}


def export_folio(row, flower, assets_root, warnings):
    key = flower["class_key"]
    details = json.loads(row["details_json"])
    english = details["english"]
    profile = flower["botanical_profile"]
    if not profile or not profile["sources"]:
        raise CatalogValidationError(f"{key}: 缺少植物档案或来源")
    require_text(flower, ("name_zh", "name_en"), key)
    require_text(profile, ("representative_name", "family", "genus", "habitat", "flowering", "scope"), key)
    require_text(english, ("family", "habitat", "season", "note"), key)
    traits = profile["traits"]
    if (len(traits) < 2 or len(english["traits"]) != len(traits)
            or any(not isinstance(trait, str) or not trait.strip() for trait in traits + english["traits"])):
        raise CatalogValidationError(f"{key}: 缺少对应的中英文辨识特征")
    photo = details["profile_photo"]
    require_text(photo, ("path", "credit", "source", "license", "license_url"), key)
    require_source(photo["source"], key)
    require_source(photo["license_url"], key)
    if photo["path"] != f"assets/botany/{key}.webp" or not (assets_root / photo["path"]).is_file():
        raise CatalogValidationError(f"{key}: 缺少植物档案配图")
    meaning = details["flower_language"]
    require_text(meaning, ("zh", "en", "locator"), key)
    require_text(meaning["source"], ("url", "title", "publisher"), key)
    require_source(meaning["source"]["url"], key)
    if outside_scope(meaning["zh"], meaning["en"], meaning["source"]["title"], meaning.get("locator")):
        raise CatalogValidationError(f"{key}: 花语出处超出收录范围")
    language = {"zh": meaning["zh"], "en": meaning["en"],
                "source": {name: meaning["source"][name] for name in ("title", "publisher", "url")},
                "locator": meaning["locator"]}
    if "note" in meaning:
        language["note"] = {name: meaning["note"][name] for name in ("zh", "en")}

    culture = []
    translations = []
    for record in flower["culture"]:
        if record["folio_position"] is None:
            continue
        context = f"{key} · 文化记录 #{record['entry_id']} · {record['title']}"
        public, translation = export_culture(record, context)
        if not record["location_verified"]:
            warnings.append(f"{context} · 待核对定位 {record['locator']}")
        culture.append(public)
        translations.append(translation)
    if not culture:
        raise CatalogValidationError(f"{key}: 缺少可发布的文学典故或用物史记录")

    evidence = []
    for record in flower["document_evidence"]:
        try:
            evidence.append(export_evidence(record))
        except ValueError as exc:
            raise CatalogValidationError(f"{key} · 摘录 #{record['evidence_id']} · {exc}") from exc
    sources = [{name: reference[name] for name in ("publisher", "title", "url")} for reference in profile["sources"]]
    for source in sources:
        require_text(source, ("title", "publisher", "url"), key)
        require_source(source["url"], key)
    return {
        "class_id": row["model_class_id"], "order": row["position"], "key": key,
        "zh": flower["name_zh"], "en": flower["name_en"],
        **({"aliases": details["aliases"]} if "aliases" in details else {}),
        "latin": profile["representative_name"],
        "profile_photo": {name: photo[name] for name in ("path", "credit", "source", "license", "license_url", "width", "height")},
        "family": profile["family"], "genus": profile["genus"], "traits": traits,
        "habitat": profile["habitat"], "season": profile["flowering"], "note": profile["scope"],
        **({"comparison": details["comparison"]} if "comparison" in details else {}),
        "sources": sources, "culture": culture, "flower_language": language,
        "biological_traits": [
            {"field": "growth_habit", "zh": profile["habitat"], "en": english["habitat"], "status": "editorial"},
            {"field": "flowering_period", "zh": profile["flowering"], "en": english["season"], "status": "editorial"},
        ],
        "morphology": [{"field": "field_marks", "zh": "；".join(traits), "en": "; ".join(english["traits"]),
                        "status": "editorial"}],
        "literary_records": culture + evidence,
        "english": {**{name: english[name] for name in ("family", "habitat", "season", "note", "traits", "comparison")
                        if name in english}, "culture": translations},
        **({"published_excerpts": evidence} if evidence else {}),
    }


def export_taxa(store, cards):
    taxa = store.rows("""SELECT species_id, taxon_id, latin_name, zh_name, en_name, family, genus, source, botany_status
        FROM taxon_profiles ORDER BY species_id""")
    by_id = {row["species_id"]: row for row in taxa}
    curated_names = {card["latin"].casefold(): card["key"] for card in cards}
    for row in taxa:
        row["page_slug"] = curated_names.get(row["latin_name"].casefold())
        row.update({section: [] for section in (*GROUPS, "literary_records")})
    for trait in store.rows("""SELECT species_id,section,field,zh,en,source_url,source_title,status
                              FROM taxon_traits ORDER BY species_id,section,field"""):
        section = trait.pop("section")
        by_id[trait.pop("species_id")][section].append(trait)
    genus_records, family_records = defaultdict(list), defaultdict(list)
    for card in cards:
        kind = (card["latin"].split()[0].casefold(), card["english"]["family"].casefold())
        origin = {"folio_key": card["key"], "latin_name": card["latin"], "zh_name": card["zh"], "en_name": card["en"]}
        genus_records[kind[0]].append(origin)
        family_records[kind[1]].append(origin)
    pending_counts = defaultdict(int)
    for entry in store.rows("""SELECT species_id,work_url AS url,work_title AS title,author,locator,excerpt,language,
                                     matched_term,review_status,review_details_json,culture_region,match_score FROM taxon_literary_records
                              WHERE review_status <> 'rejected'
                              ORDER BY CASE review_status WHEN 'approved' THEN 0 ELSE 1 END, match_score DESC, work_title, locator, url"""):
        if outside_scope(entry["title"], entry["author"], entry["excerpt"]):
            continue
        row = by_id[entry.pop("species_id")]
        detail = entry.pop("review_details_json")
        if detail:
            entry["review_details"] = json.loads(detail)
        pending = entry["review_status"] == "pending"
        if not pending or pending_counts[row["species_id"]] < 6:
            row["literary_records"].append({**entry, "provenance_type": "corpus_match"})
            if pending:
                pending_counts[row["species_id"]] += 1
    for row in taxa:
        if row["page_slug"] or any(entry["review_status"] == "approved" for entry in row["literary_records"]):
            continue
        for relation, related in (("genus", genus_records[row["genus"].casefold()]),
                                  ("family", family_records[row["family"].casefold()])):
            origins = [origin for origin in related if origin["latin_name"].casefold() != row["latin_name"].casefold()]
            if origins:
                row["literary_context"] = {"relation": relation, "origins": origins[:2]}
                break
    return taxa


def coverage_errors(cards, index):
    by_key = {card["key"]: card for card in cards}
    errors = []
    for row in catalog(25):
        card = by_key.get(row["key"])
        if card is None or card["class_id"] != row["class_id"]:
            errors.append(f"Bloom 25 · {row['key']} · 缺少书页或类别编号不匹配")
    if index is None:
        index = DEFAULT_INDEX if DEFAULT_INDEX.is_file() else GALLERY_MANIFEST
    data = json.loads(index.read_text(encoding="utf-8-sig"))
    references = data["references"] if "references" in data else data["species"]
    species = {(row["species_id"], row.get("page_slug")) for row in references}
    if not species:
        errors.append("BioCLIP · 索引未包含任何物种")
    for identifier, key in sorted(species, key=lambda pair: (pair[0], pair[1] or "")):
        if key not in by_key:
            errors.append(f"BioCLIP · {identifier} · 缺少对应书页 ({key or '未指定'})")
    return errors


def write_atomic(path, content):
    with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False) as output:
        temp = Path(output.name)
        try:
            output.write(content)
            output.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def compact_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n"


def publish_taxa(folder, rows):
    folder.mkdir(parents=True, exist_ok=True)
    buckets = [{} for _ in range(TAXA_BUCKETS)]
    index_rows = []
    for row in rows:
        key = row["species_id"]
        index_rows.append({field: row[field] for field in TAXA_INDEX_FIELDS})
        buckets[row["taxon_id"] % TAXA_BUCKETS][key] = {
            field: value for field, value in row.items() if field not in TAXA_INDEX_FIELDS and field != "taxon_id"
        }
    names, sizes = [], []
    for offset, bucket in enumerate(buckets):
        payload = compact_json(bucket)
        encoded = payload.encode("utf-8")
        digest = sha256(encoded).hexdigest()[:16]
        filename = f"detail-{offset:02d}-{digest}.json"
        if not (folder / filename).is_file():
            write_atomic(folder / filename, payload)
        names.append(filename)
        sizes.append(len(encoded))
    manifest = compact_json({"schema": 1, "index": index_rows, "buckets": names})
    write_atomic(folder / "index.json", manifest)
    return {"index_bytes": len(manifest.encode("utf-8")), "max_bucket_bytes": max(sizes), "bucket_count": len(names)}


def publish(database=DEFAULT_DB, output=DEFAULT_OUTPUT, index=None, *, assets_root=ROOT):
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        if db.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
            raise CatalogValidationError("请先运行 src/migrate_unified_db.py 合流知识库")
        store = KnowledgeStore(db)
        cards, warnings, errors = [], [], []
        for row in store.rows("SELECT * FROM folio_details ORDER BY position"):
            try:
                cards.append(export_folio(row, store.flower(row["class_key"]), assets_root, warnings))
            except (ValueError, KeyError, TypeError) as exc:
                errors.append(f"{row['class_key']} · {exc}")
        errors.extend(coverage_errors(cards, index))
        if errors:
            raise CatalogValidationError("\n".join(errors))
        generated = PREFIX + json.dumps(cards, ensure_ascii=False, indent=2) + SUFFIX
        taxa = export_taxa(store, cards)
    write_atomic(output, generated)
    atlas = publish_taxa(output.parent / "taxa", taxa) if taxa else {}
    return {"folios": len(cards), "culture": sum(len(card["culture"]) for card in cards),
            "published_excerpts": sum(len(card.get("published_excerpts", [])) for card in cards),
            "taxa": len(taxa),
            "atlas": atlas,
            "locator_warnings": warnings}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--index", type=Path, help="BioCLIP 索引的 JSON 元数据")
    args = parser.parse_args()
    try:
        result = publish(args.db, args.output, args.index)
    except (CatalogValidationError, OSError, sqlite3.Error, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"书页发布失败：{exc}\n")
    for warning in result.pop("locator_warnings"):
        print(warning, file=sys.stderr)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
