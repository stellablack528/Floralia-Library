"""Stage and approve new folios or cultural entries in the main SQLite catalog."""

import argparse
import json
from pathlib import Path
import re
import sqlite3
from culture_scope import curated_region, outside_scope

from knowledge_store import DEFAULT_DB, PROVENANCE_TYPES, ROOT, open_store
from migrate_unified_db import STRUCTURAL_LOCATOR, merge_folios, ordered_json
from sync_web_cards import export_folio


def ensure_drafts(store):
    store.db.execute("""CREATE TABLE IF NOT EXISTS catalog_drafts (
        draft_id INTEGER PRIMARY KEY,
        kind TEXT NOT NULL CHECK(kind IN ('folio', 'culture')),
        class_key TEXT NOT NULL,
        payload TEXT NOT NULL CHECK(json_valid(payload)),
        approved_at TEXT
    ) STRICT""")


def stage_taxon(store, taxon):
    key = taxon["species_id"]
    store.db.execute("BEGIN IMMEDIATE")
    ensure_drafts(store)
    if store.has_folio(key):
        return {"status": "published", "key": key, "created": False}
    existing = store.db.execute(
        "SELECT draft_id FROM catalog_drafts WHERE kind = 'folio' AND class_key = ? AND approved_at IS NULL ORDER BY draft_id LIMIT 1",
        (key,)).fetchone()
    if existing:
        return {"status": "pending", "draft_id": existing[0], "created": False}
    payload = {"taxon": taxon, "zh": taxon["zh_name"], "en": taxon["en_name"], "latin": taxon["latin_name"]}
    row = store.db.execute("INSERT INTO catalog_drafts(kind,class_key,payload) VALUES('folio',?,?)",
                           (key, ordered_json(payload)))
    return {"status": "pending", "draft_id": row.lastrowid, "created": True}


def check_citation(entry):
    provenance = entry.get("provenance_type")
    if (provenance not in PROVENANCE_TYPES
            or (provenance == "original_quote") != bool(entry.get("excerpt", "").strip())
            or not STRUCTURAL_LOCATOR.search(entry.get("locator", ""))):
        raise ValueError("请核对出处类型，并填写具体页码、卷、章节或诗句位置。")


def approve(store, draft):
    key = draft["class_key"]
    payload = json.loads(draft["payload"])
    if draft["kind"] == "folio":
        if store.has_folio(key):
            raise ValueError(f"书页已存在：{key}")
        if "taxon" in payload and "culture" not in payload:
            raise ValueError("请先用 revise 补齐植物档案与文化资料，再审核这份草稿。")
        for record in payload["culture"]:
            check_citation(record)
        order = store.db.execute("SELECT coalesce(max(position), 0) + 1 FROM folio_details").fetchone()[0]
        merge_folios(store, [{**payload, "key": key, "order": order, "class_id": None}])
    else:
        if not store.has_folio(key):
            raise ValueError(f"请先审核对应书页：{key}")
        record = payload["record"]
        check_citation(record)
        if outside_scope(*(record.get(name) for name in ("title", "creator", "theme", "our_summary", "scope", "excerpt"))):
            raise ValueError("文化出处超出收录范围。")
        position = store.db.execute("SELECT coalesce(max(folio_position), 0) + 1 FROM cultural_entries WHERE class_key = ?",
                                    (key,)).fetchone()[0]
        store.add("cultural_entries", class_key=key, source_id=store._source_id(record),
                  kind=record["kind"], theme=record["theme"], creator=record["creator"], locator=record["locator"],
                  summary=record["our_summary"], scope=record["scope"], checked_on=record["checked_on"],
                  excerpt=record.get("excerpt"), excerpt_language=record.get("excerpt_language"),
                  citation_title=record["title"], citation_publisher=record["publisher"],
                  provenance_type=record["provenance_type"], location_verified=1, folio_position=position,
                  culture_region=curated_region(record),
                  translation_json=ordered_json(payload["translation"]))
    folio, = store.rows("SELECT * FROM folio_details WHERE class_key = ?", (key,))
    export_folio(folio, store.flower(key), ROOT, [])
    store.db.execute("UPDATE catalog_drafts SET approved_at = CURRENT_TIMESTAMP WHERE draft_id = ?",
                     (draft["draft_id"],))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    actions = parser.add_subparsers(dest="action", required=True)
    stage = actions.add_parser("stage")
    stage.add_argument("kind", choices=("folio", "culture"))
    stage.add_argument("class_key")
    stage.add_argument("input", type=Path)
    actions.add_parser("pending")
    show = actions.add_parser("show")
    show.add_argument("draft_id", type=int)
    revise = actions.add_parser("revise")
    revise.add_argument("draft_id", type=int)
    revise.add_argument("input", type=Path)
    review = actions.add_parser("approve")
    review.add_argument("draft_id", type=int)
    args = parser.parse_args()
    try:
        with open_store(args.db) as store:
            store.db.execute("BEGIN IMMEDIATE")
            ensure_drafts(store)
            if args.action == "stage":
                if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", args.class_key):
                    raise ValueError("书页代号应使用小写英文字母、数字和连字符。")
                payload = json.loads(args.input.read_text(encoding="utf-8-sig"))
                if not isinstance(payload, dict):
                    raise ValueError("草稿须为 JSON 对象。")
                row = store.db.execute("INSERT INTO catalog_drafts(kind,class_key,payload) VALUES(?,?,?)",
                                       (args.kind, args.class_key, ordered_json(payload)))
                result = {"draft_id": row.lastrowid, "status": "pending"}
            elif args.action == "pending":
                result = store.rows("SELECT draft_id,kind,class_key FROM catalog_drafts WHERE approved_at IS NULL ORDER BY draft_id")
            else:
                draft = store.db.execute("SELECT * FROM catalog_drafts WHERE draft_id = ? AND approved_at IS NULL",
                                         (args.draft_id,)).fetchone()
                if draft is None:
                    raise ValueError("找不到待审核草稿。")
                if args.action == "show":
                    result = {**dict(draft), "payload": json.loads(draft["payload"])}
                elif args.action == "revise":
                    changes = json.loads(args.input.read_text(encoding="utf-8-sig"))
                    if not isinstance(changes, dict):
                        raise ValueError("草稿须为 JSON 对象。")
                    payload = {**json.loads(draft["payload"]), **changes}
                    store.db.execute("UPDATE catalog_drafts SET payload = ? WHERE draft_id = ?",
                                     (ordered_json(payload), args.draft_id))
                    result = {"draft_id": args.draft_id, "status": "pending"}
                else:
                    approve(store, draft)
                    result = {"draft_id": args.draft_id, "status": "approved", "key": draft["class_key"]}
        print(json.dumps(result, ensure_ascii=False))
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.exit(1, f"书页审核失败：{exc}\n")


if __name__ == "__main__":
    main()
