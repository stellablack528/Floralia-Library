"""Import a bilingual, source-checked botanical batch into Floralia SQLite."""

import argparse
import json
from pathlib import Path

from knowledge_store import DEFAULT_DB, initialize, open_store
from taxon_knowledge import GROUPS, public_url, seed_taxa


def import_batch(store, catalog, batch):
    by_id = {row["species_id"]: row for row in catalog}
    sections = {field: section for section, fields in GROUPS.items() for field in fields}
    seen = set()
    changed = 0
    for entry in batch:
        key = entry["species_id"]
        if key in seen or key not in by_id or by_id[key]["latin_name"] != entry["latin_name"]:
            raise ValueError(f"Duplicate or mismatched species: {key}")
        seen.add(key)
        for field, values in entry["traits"].items():
            zh, en, source_id = values
            source = entry["sources"][source_id]
            if field not in sections or not all(isinstance(value, str) and value.strip()
                                                for value in (zh, en, source["title"], source["url"])):
                raise ValueError(f"{key}: invalid field {field}")
            if not public_url(source["url"]):
                raise ValueError(f"{key}: invalid source URL")
            result = store.db.execute("""INSERT INTO taxon_traits
                (species_id,section,field,zh,en,source_url,source_title,status)
                VALUES (?,?,?,?,?,?,?,'reviewed')
                ON CONFLICT(species_id,section,field) DO UPDATE SET
                    zh=excluded.zh, en=excluded.en, source_url=excluded.source_url,
                    source_title=excluded.source_title, status=excluded.status
                WHERE taxon_traits.status='automatic'""",
                (key, sections[field], field, zh, en, source["url"], source["title"]))
            changed += result.rowcount
        has_both = store.db.execute(
            "SELECT COUNT(DISTINCT section) FROM taxon_traits WHERE species_id=?", (key,)).fetchone()[0] == 2
        store.db.execute("""UPDATE taxon_profiles SET botany_status=?, botany_checked_at=CURRENT_TIMESTAMP
            WHERE species_id=? AND (botany_status<>? OR botany_checked_at IS NULL)""",
            ("collected" if has_both else "partial", key, "collected" if has_both else "partial"))
    return {"species": len(seen), "inserted_or_replaced_fields": changed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()
    batch = json.loads(args.batch.read_text(encoding="utf-8-sig"))
    if not isinstance(batch, list) or not batch:
        parser.error("Expected a nonempty list of reviewed plant entries.")
    initialize(args.db)
    with open_store(args.db) as store:
        result = import_batch(store, seed_taxa(store.db), batch)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
