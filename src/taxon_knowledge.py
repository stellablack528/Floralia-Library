"""Read and seed the taxonomic knowledge catalog independently of recognition."""

import json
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
