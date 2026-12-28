"""Read and seed the taxonomic knowledge catalog independently of recognition."""

import json
from hashlib import sha256
from urllib.parse import urlsplit

from knowledge_store import ROOT

CATALOG = ROOT / "data/taxa/common_plants.json"
GROUPS = {
    "biological_traits": ("life_form", "flowering_period", "native_range", "growth_habit", "light", "cold_hardiness"),
    "morphology": ("flower_shape", "flower_color", "petals", "inflorescence", "leaf_shape", "height"),
}


def public_url(url):
    parts = urlsplit(url)
    return parts.scheme == "https" and bool(parts.hostname) and not (parts.username or parts.password)


def seed_taxa(db, catalog=CATALOG):
    rows = json.loads(catalog.read_text(encoding="utf-8-sig"))
    if not isinstance(rows, list) or not rows:
        raise ValueError("Plant catalog is empty.")
    ids, names = set(), set()
    values = []
    for row in rows:
        keys = ("species_id", "taxon_id", "latin_name", "zh_name", "en_name", "family", "genus", "source")
        values_row = tuple(row[key] for key in keys)
        identifier, number, name = values_row[:3]
        aliases = row.get("aliases", [])
        if (type(number) is not int or number < 1 or identifier != f"inat-{number}" or identifier in ids
                or any(not isinstance(value, str) or not value.strip() for value in values_row[2:])
                or name.casefold() in names or not public_url(row["source"])
                or not isinstance(aliases, list) or any(not isinstance(term, str) or not term.strip() for term in aliases)):
            raise ValueError(f"Invalid or duplicate taxon: {identifier}")
        ids.add(identifier)
        names.add(name.casefold())
        values.append((*values_row, json.dumps(aliases, ensure_ascii=False)))
    db.executemany(
        """INSERT INTO taxon_profiles(species_id,taxon_id,latin_name,zh_name,en_name,family,genus,source,aliases_json)
           VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(species_id) DO UPDATE SET
           latin_name=excluded.latin_name, zh_name=excluded.zh_name, en_name=excluded.en_name,
           family=excluded.family, genus=excluded.genus, source=excluded.source, aliases_json=excluded.aliases_json""",
        values)
    return rows


def seed_published_atlas(db, directory):
    """Initialize a new local database from the checked-in public atlas."""
    db.execute("BEGIN IMMEDIATE")
    if db.execute("SELECT 1 FROM taxon_profiles LIMIT 1").fetchone():
        return
    manifest = json.loads((directory / "index.json").read_bytes())
    details = {}
    for name in manifest["buckets"]:
        path = directory / name
        if path.parent != directory or path.suffix != ".json":
            raise ValueError("图鉴分片路径无效。")
        content = path.read_bytes()
        if not name.endswith(f"-{sha256(content).hexdigest()[:16]}.json"):
            raise ValueError(f"图鉴分片校验失败：{name}")
        details.update(json.loads(content))
    ids = {row["species_id"] for row in seed_taxa(db)}
    if ids != set(details) or ids != {row["species_id"] for row in manifest["index"]}:
        raise ValueError("发布的图鉴与物种名录不一致。")
    for row in manifest["index"]:
        key = row["species_id"]
        db.execute("UPDATE taxon_profiles SET botany_status=? WHERE species_id=?", (row["botany_status"], key))
        detail = details[key]
        for section in GROUPS:
            db.executemany("""INSERT INTO taxon_traits
                (species_id,section,field,zh,en,source_url,source_title,status) VALUES (?,?,?,?,?,?,?,?)""",
                [(key, section, *(trait[field] for field in ("field", "zh", "en", "source_url", "source_title", "status")))
                 for trait in detail[section]])
        db.executemany("""INSERT INTO taxon_literary_records
            (species_id,work_url,work_title,author,locator,excerpt,language,matched_term,review_status,
             culture_region,match_score,review_details_json) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            [(key, *(record[field] for field in ("url", "title", "author", "locator", "excerpt", "language", "matched_term",
                                               "review_status", "culture_region", "match_score")),
              json.dumps(record["review_details"], ensure_ascii=False) if "review_details" in record else None)
             for record in detail["literary_records"]])
