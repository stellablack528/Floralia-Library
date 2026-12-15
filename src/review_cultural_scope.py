"""Apply the recorded culture-scope audit to the current SQLite folios."""

import argparse
import json
from pathlib import Path

from culture_scope import curated_region, outside_scope
from knowledge_store import DEFAULT_DB, ROOT, initialize, open_store


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--batch", type=Path, default=ROOT / "data/taxa/cultural_scope_01.json")
    args = parser.parse_args()
    changes = json.loads(args.batch.read_text(encoding="utf-8"))
    initialize(args.db)
    with open_store(args.db) as store:
        for change in changes:
            key, record = change["class_key"], change["record"]
            if outside_scope(*record.values(), *change["translation"]):
                raise ValueError(f"Out-of-scope replacement: {key}")
            rows = store.rows("""SELECT c.entry_id,c.folio_position,s.url FROM cultural_entries c
                JOIN sources s USING(source_id) WHERE c.class_key=? AND s.url IN (?,?)""",
                (key, change["old_url"], record["url"]))
            if len(rows) != 1:
                raise ValueError(f"Expected one record to review: {key}")
            entry = rows[0]
            source = store._source_id(record)
            position = entry["folio_position"] or 1
            store.db.execute("UPDATE cultural_entries SET folio_position=NULL WHERE class_key=? AND folio_position=? AND entry_id<>?",
                             (key, position, entry["entry_id"]))
            store.update("cultural_entries", entry["entry_id"], source_id=source, kind=record["kind"],
                         theme=record["theme"], creator=record["creator"], locator=record["locator"],
                         summary=record["our_summary"], scope=record["scope"], checked_on=record["checked_on"],
                         excerpt=record.get("excerpt"), excerpt_language=record.get("excerpt_language"),
                         citation_title=record["title"], citation_publisher=record["publisher"],
                         provenance_type="original_quote" if record.get("excerpt") else "editorial_summary",
                         location_verified=1, folio_position=position, culture_region=curated_region(record),
                         translation_json=json.dumps(change["translation"], ensure_ascii=False))
            if "meaning" in change:
                row, = store.rows("SELECT details_json FROM folio_details WHERE class_key=?", (key,))
                details = json.loads(row["details_json"])
                details["flower_language"] = {**change["meaning"],
                    "source": {name: record[name] for name in ("title", "publisher", "url")}}
                store.db.execute("UPDATE folio_details SET details_json=? WHERE class_key=?",
                                 (json.dumps(details, ensure_ascii=False, sort_keys=True), key))
        print(json.dumps({"reviewed": [row["class_key"] for row in changes]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
