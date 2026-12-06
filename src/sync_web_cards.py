"""Validate and export the botanical folios for the Web library."""

from __future__ import annotations

import argparse
from contextlib import closing
import json
import re
import sqlite3
from collections import defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

from flower_catalog import catalog
from knowledge_store import KnowledgeStore, SCHEMA_VERSION


ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE = ROOT / "knowledge"
PUBLISHED_EXCERPTS = KNOWLEDGE / "published_excerpts.json"
classes = json.loads((KNOWLEDGE / "classes.json").read_text(encoding="utf-8"))
extra_folios = json.loads((KNOWLEDGE / "extra_folios.json").read_text(encoding="utf-8"))
english_folios = json.loads((KNOWLEDGE / "folio_english.json").read_text(encoding="utf-8"))
profiles = json.loads((KNOWLEDGE / "botanical_profiles.json").read_text(encoding="utf-8"))
sources = json.loads((KNOWLEDGE / "cultural_sources.json").read_text(encoding="utf-8"))
flower_language = json.loads((KNOWLEDGE / "flower_language.json").read_text(encoding="utf-8"))
profile_photos = json.loads((KNOWLEDGE / "profile_photos.json").read_text(encoding="utf-8"))
PHOTO_LICENSES = {
    "cc0": ("CC0 1.0", "https://creativecommons.org/publicdomain/zero/1.0/"),
    "cc-by": ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"),
    "cc-by-sa": ("CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/"),
    "cc-by-sa-3.0": ("CC BY-SA 3.0", "https://creativecommons.org/licenses/by-sa/3.0/"),
    "cc-by-nc": ("CC BY-NC 4.0", "https://creativecommons.org/licenses/by-nc/4.0/"),
    "cc-by-nc-sa": ("CC BY-NC-SA 4.0", "https://creativecommons.org/licenses/by-nc-sa/4.0/"),
}
PHOTO_TAXON_SYNONYMS = {"Anemonoides nemorosa": "Anemone nemorosa"}
PUBLISHED_READING_KINDS = {
    "诗歌", "童话", "史诗与名字", "小说", "小说与名字", "诗歌与名字",
    "戏剧", "戏剧与象征", "宋诗", "散文", "宋词", "唐诗", "神话", "林地传说", "用物史",
}
culture = defaultdict(list)
for record in sources["verified_items"]:
    culture[record["class_key"]].append(record)

class_keys = {item["key"] for item in classes}
if [item["class_id"] for item in classes] != list(range(17)) or len(class_keys) != 17:
    raise ValueError("Expected all 17 Flower17 class IDs and unique keys in dataset order")
folio_keys = class_keys | extra_folios.keys()
if english_folios.keys() != folio_keys:
    raise ValueError("Every folio must have English content")
if flower_language["entries"].keys() != folio_keys:
    raise ValueError("Every folio must have exactly one flower-language entry")
if profile_photos.keys() != folio_keys:
    missing, unknown = folio_keys - profile_photos.keys(), profile_photos.keys() - folio_keys
    raise ValueError(f"Profile photos: missing {sorted(missing)}, unknown {sorted(unknown)}")
if class_keys & extra_folios.keys() or any(not re.fullmatch(r"[a-z]+(?:-[a-z]+)*", key) for key in extra_folios):
    raise ValueError("Additional folio keys must be unique and use lowercase words separated by hyphens")
for name, records in (("botanical profiles", profiles), ("cultural records", culture)):
    missing, unknown = class_keys - records.keys(), records.keys() - class_keys
    if missing or unknown:
        raise ValueError(f"Invalid {name}: missing {sorted(missing)}, unknown {sorted(unknown)}")


def require_text(record: dict, fields: tuple[str, ...], context: str) -> None:
    for field in fields:
        if not isinstance(record.get(field), str) or not record[field].strip():
            raise ValueError(f"{context}: {field} must be nonempty text")


def require_https(value: str, context: str) -> None:
    url = urlsplit(value)
    if url.scheme != "https" or not url.hostname or url.username or url.password:
        raise ValueError(f"{context}: expected a public HTTPS source URL")


def require_source(record: dict, context: str) -> None:
    require_text(record, ("title", "publisher", "url"), context)
    require_https(record["url"], context)


def taxon_words(name: str) -> list[str]:
    return name.replace("×", " ").casefold().split()


def make_profile_photo(key: str, species: str) -> dict:
    photo = profile_photos[key]
    context = f"{key}: profile photo"
    require_text(photo, ("taxon", "credit", "license", "source"), context)
    allowed = [species, PHOTO_TAXON_SYNONYMS.get(species, species)]
    if taxon_words(photo["taxon"]) not in [taxon_words(name) for name in allowed]:
        raise ValueError(f"{context}: {photo['taxon']} does not match {species}")
    require_https(photo["source"], context)
    if photo["license"] not in PHOTO_LICENSES:
        raise ValueError(f"{context}: unsupported photo license {photo['license']}")
    if not all(type(photo.get(dim)) is int and photo[dim] > 0 for dim in ("width", "height")):
        raise ValueError(f"{context}: expected positive image dimensions")
    path = f"assets/botany/{key}.webp"
    assets_root = ROOT / "web" if (ROOT / "web" / "index.html").is_file() else ROOT
    with (assets_root / path).open("rb") as image:
        header = image.read(12)
    if header[:4] != b"RIFF" or header[8:] != b"WEBP":
        raise ValueError(f"{context}: invalid WebP asset")
    label, url = PHOTO_LICENSES[photo["license"]]
    return {"path": path, "credit": photo["credit"], "source": photo["source"], "license": label,
            "license_url": url, "width": photo["width"], "height": photo["height"]}


def select_excerpts(path: Path, ids: list[int]) -> list[dict]:
    if any(value < 1 for value in ids) or len(set(ids)) != len(ids):
        raise ValueError("Select unique, positive evidence IDs")
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        if db.execute("PRAGMA user_version").fetchone()[0] not in (2, SCHEMA_VERSION):
            raise ValueError(f"Open a Floralia database with schema version 2 or {SCHEMA_VERSION}")
        db.execute("BEGIN")
        store = KnowledgeStore(db)
        requested = set(ids)
        records = [record for key in sorted(folio_keys) for record in store.source_evidence(key)
                   if record["evidence_id"] in requested]
        missing = requested - {record["evidence_id"] for record in records}
        if missing:
            raise ValueError(f"Evidence lacks a known folio or verified original-source status: {sorted(missing)}")
        fields = ("evidence_id", "class_key", "topic", "excerpt", "content", "author", "title", "source_url", "page_number")
        return [{**{field: record[field] for field in fields},
                 **{field: record[field] for field in ("publication_year", "translation") if record[field] is not None}}
                for record in records]


def group_excerpts(records: list[dict]) -> dict:
    grouped = defaultdict(list)
    seen = set()
    for record in records:
        key = record.get("class_key")
        evidence_id = record.get("evidence_id")
        context = f"Evidence {evidence_id} ({key})"
        if type(evidence_id) is not int or evidence_id < 1 or evidence_id in seen or key not in folio_keys:
            raise ValueError(f"{context}: expected a unique ID and a known flower folio")
        require_text(record, ("topic", "excerpt", "content", "author", "title", "source_url"), context)
        require_https(record["source_url"], context)
        if type(record.get("page_number")) is not int or record["page_number"] < 1:
            raise ValueError(f"{context}: expected a positive PDF page number")
        if "translation" in record:
            require_text(record, ("translation",), context)
        if "publication_year" in record and type(record["publication_year"]) is not int:
            raise ValueError(f"{context}: publication_year must be an integer")
        seen.add(evidence_id)
        public_fields = ("topic", "excerpt", "content", "author", "title", "source_url", "page_number",
                         "publication_year", "translation")
        grouped[key].append({field: record[field] for field in public_fields if field in record})
    return grouped


def write_atomic(path: Path, content: str) -> None:
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
        temp = Path(output.name)
        try:
            output.write(content)
            output.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


for source_key, source in flower_language["sources"].items():
    require_source(source, source_key)
for key, meaning in flower_language["entries"].items():
    require_text(meaning, ("zh", "en", "source", "locator"), key)
    if meaning["source"] not in flower_language["sources"]:
        raise ValueError(f"{key}: unknown flower-language source")
    if "note" in meaning:
        require_text(meaning["note"], ("zh", "en"), key)


def make_card(key: str, item: dict, profile: dict, records: list, order: int) -> dict:
    require_text(item, ("name_zh", "name_en"), key)
    require_text(profile, ("representative_name", "family", "genus", "habitat", "flowering", "scope"), key)
    traits = profile["traits"]
    if len(traits) < 2 or not all(isinstance(trait, str) and trait.strip() for trait in traits):
        raise ValueError(f"{key}: expected at least two visible traits")
    if not profile["references"]:
        raise ValueError(f"{key}: expected a botanical source")
    for source in profile["references"]:
        require_source(source, key)
    if "comparison" in profile:
        require_text(profile, ("comparison",), key)
    english = english_folios[key]
    require_text(english, ("family", "habitat", "season", "note"), key)
    if "comparison" in english:
        require_text(english, ("comparison",), key)
    if len(english["culture"]) != len(records) or len(english["traits"]) != len(traits):
        raise ValueError(f"{key}: English traits and cultural records must match the folio")
    published = []
    english_culture = []
    for record, translation in zip(records, english["culture"], strict=True):
        if record["kind"] not in PUBLISHED_READING_KINDS:
            continue
        require_source(record, key)
        require_text(record, ("kind", "theme", "creator", "locator", "our_summary", "scope", "checked_on"), key)
        if "excerpt" in record or "excerpt_language" in record:
            require_text(record, ("excerpt",), key)
            if "excerpt_language" in record:
                require_text(record, ("excerpt_language",), key)
        published.append({field: value for field, value in record.items() if field != "class_key"})
        english_culture.append(translation)
    meaning = flower_language["entries"][key]
    return {
        "class_id": item.get("class_id"),
        "order": order,
        "key": key,
        "zh": item["name_zh"],
        "en": item["name_en"],
        **({"aliases": item["aliases"]} if "aliases" in item else {}),
        "latin": profile["representative_name"],
        "profile_photo": make_profile_photo(key, profile["representative_name"]),
        "family": profile["family"],
        "genus": profile["genus"],
        "traits": traits,
        "habitat": profile["habitat"],
        "season": profile["flowering"],
        "note": profile["scope"],
        **({"comparison": profile["comparison"]} if "comparison" in profile else {}),
        "sources": profile["references"],
        "culture": published,
        "flower_language": {**meaning, "source": flower_language["sources"][meaning["source"]]},
        "english": {
            **{field: english[field] for field in ("family", "habitat", "season", "note", "traits")},
            **({"comparison": english["comparison"]} if "comparison" in english else {}),
            "culture": english_culture,
        },
    }


cards = [
    make_card(item["key"], item, profiles[item["key"]], culture[item["key"]], order)
    for order, item in enumerate(classes, start=1)
]
for order, (key, item) in enumerate(extra_folios.items(), start=len(cards) + 1):
    if "class_id" in item:
        raise ValueError(f"{key}: a library-only folio must not declare a model class ID")
    aliases = item.get("aliases", [])
    if not isinstance(aliases, list) or any(not isinstance(alias, str) or not alias.strip() for alias in aliases):
        raise ValueError(f"{key}: aliases must be a list of nonempty names")
    cards.append(make_card(key, item, item["profile"], item["culture"], order))

class_ids = {item["key"]: item["class_id"] for item in catalog()}
for card in cards:
    card["class_id"] = class_ids.get(card["key"])
gallery_manifest = ROOT / "data/bioclip_gallery/manifest.json"
if gallery_manifest.is_file():
    cards_by_key = {card["key"]: card for card in cards}
    for item in json.loads(gallery_manifest.read_text(encoding="utf-8"))["species"]:
        card = cards_by_key.get(item.get("page_slug"))
        if not card or card["latin"] != item["scientific_name"] or not any(row.get("excerpt") for row in card["culture"]):
            raise ValueError(f"BioCLIP species {item['species_id']} needs a matching folio with a sourced excerpt")

prefix = """/* Generated from knowledge files. See docs/knowledge.md for sources.
   Edit those source files, then run src/sync_web_cards.py. */
window.FF = window.FF || {};
FF.data = { flowers: """
suffix = """ };
FF.data.byKey = function (key) {
  return this.flowers.find(f => f.key === key) || null;
};
"""
js_dir = ROOT / "web" / "js" if (ROOT / "web" / "js").is_dir() else ROOT / "js"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-db", type=Path, help="Read approved excerpts from a local Floralia database")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--publish-evidence", type=int, nargs="+", metavar="ID",
                           help="Complete set of excerpt IDs for the new public snapshot")
    selection.add_argument("--clear-evidence", action="store_true", help="Withdraw every published excerpt")
    args = parser.parse_args()
    if bool(args.evidence_db) != bool(args.publish_evidence):
        parser.error("--evidence-db and --publish-evidence must be supplied together")
    if args.evidence_db:
        records = select_excerpts(args.evidence_db, args.publish_evidence)
    elif args.clear_evidence:
        records = []
    else:
        records = json.loads(PUBLISHED_EXCERPTS.read_text(encoding="utf-8"))
    published_by_key = group_excerpts(records)
    for card in cards:
        if card["key"] in published_by_key:
            card["published_excerpts"] = published_by_key[card["key"]]
    generated = prefix + json.dumps(cards, ensure_ascii=False, indent=2) + suffix
    if args.evidence_db or args.clear_evidence:
        write_atomic(PUBLISHED_EXCERPTS, json.dumps(records, ensure_ascii=False, indent=2) + "\n")
    output = js_dir / "data.js"
    write_atomic(output, generated)
    print(f"Updated {output} with {len(cards)} folios and {len(records)} published excerpts")


if __name__ == "__main__":
    main()
