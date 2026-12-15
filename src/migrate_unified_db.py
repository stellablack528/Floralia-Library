"""Import the legacy folios and local review database into the main knowledge database."""

import argparse
import json
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from knowledge_store import DEFAULT_DB, ROOT, initialize, open_store
from culture_scope import curated_region, outside_scope

DEFAULT_FOLIOS = ROOT / "js/data.js"
DEFAULT_PREVIEW = DEFAULT_DB.parent / "p1-p2-preview/review.sqlite3"
PUBLIC_REVIEW_BASELINE = ROOT / "knowledge/published_excerpts.json"
FOLIO_MIGRATION = "unified-folios-v1"
PREVIEW_MIGRATION = "p1-p2-review-v1"
PUBLIC_REVIEW_MIGRATION = "p1-p2-approved-baseline-v1"
STRUCTURAL_LOCATOR = re.compile(
    r"(?:第\s*)?[\d一二三四五六七八九十百千]+(?:\s*[–—-]\s*\d+)?\s*[页卷章节幕场行号]"
    r"|[卷章]\s*\d+|卷[一二三四五六七八九十百千]+"
    r"|首[章节]|(?:首句|首两行|[前末][一二两三四]句|第[一二三四五六七八九十、]+句)"
    r"|附录[一二三四五六七八九十\d]+|^其[一二三四五六七八九十]+[，,]"
)


def ordered_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def read_folios(path):
    prefix = "FF.data = { flowers: "
    source = path.read_text(encoding="utf-8-sig")
    return json.JSONDecoder().raw_decode(source.split(prefix, 1)[1].lstrip())[0]


def merge_folios(store, cards):
    for card in cards:
        key = card["key"]
        model_id = card["class_id"]
        if model_id is not None:
            row = store.db.execute("SELECT class_id FROM flower_classes WHERE class_key = ?", (key,)).fetchone()
            if row is None or row["class_id"] != model_id:
                raise ValueError(f"{key}: 书页编号与模型类别编号不一致")
        store.db.execute(
            """INSERT INTO flower_classes (class_key, class_id, name_zh, name_en, scientific_name, scientific_name_note)
               VALUES (?, (SELECT coalesce(max(class_id), -1) + 1 FROM flower_classes), ?, ?, ?, ?)
               ON CONFLICT(class_key) DO NOTHING""",
            (key, card["zh"], card["en"], card["latin"], card["note"]),
        )
        if not store.get("botanical_profiles", key):
            store.add("botanical_profiles", class_key=key, representative_name=card["latin"],
                      family=card["family"], genus=card["genus"], traits_json=ordered_json(card["traits"]),
                      habitat=card["habitat"], flowering=card["season"], scope=card["note"])
            store.set_botanical_sources(key, [store._source_id(source) for source in card["sources"]])
        detail_fields = ("aliases", "profile_photo", "comparison", "flower_language")
        details = {name: card[name] for name in detail_fields if name in card}
        details["english"] = {name: value for name, value in card["english"].items() if name != "culture"}
        store.db.execute("INSERT INTO folio_details VALUES (?, ?, ?, ?)",
                         (key, card["order"], model_id, ordered_json(details)))
        for position, (entry, translation) in enumerate(zip(card["culture"], card["english"]["culture"], strict=True), 1):
            if outside_scope(*(entry.get(name) for name in ("title", "creator", "theme", "our_summary", "scope", "excerpt"))):
                raise ValueError(f"{key}: 文化出处超出收录范围")
            source_id = store._source_id(entry)
            excerpt = entry.get("excerpt")
            store.db.execute(
                """INSERT INTO cultural_entries
                   (class_key, source_id, kind, theme, creator, locator, summary, scope, checked_on,
                    excerpt, excerpt_language, citation_title, citation_publisher, provenance_type,
                    location_verified, folio_position, translation_json, culture_region)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(class_key, source_id, locator) DO UPDATE SET
                       excerpt = excluded.excerpt, excerpt_language = excluded.excerpt_language,
                       citation_title = excluded.citation_title, citation_publisher = excluded.citation_publisher,
                       provenance_type = excluded.provenance_type, location_verified = excluded.location_verified,
                       folio_position = excluded.folio_position, translation_json = excluded.translation_json,
                       culture_region = excluded.culture_region""",
                (key, source_id, entry["kind"], entry["theme"], entry["creator"], entry["locator"], entry["our_summary"],
                 entry["scope"], entry["checked_on"], excerpt, entry.get("excerpt_language"), entry["title"], entry["publisher"],
                 "original_quote" if excerpt else "editorial_summary",
                 int(bool(STRUCTURAL_LOCATOR.search(entry["locator"]))), position, ordered_json(translation), curated_region(entry)),
            )


def legacy_rows(path):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as source:
        source.row_factory = sqlite3.Row
        source.execute("BEGIN")
        tables = ("documents", "document_parses", "document_pages", "document_evidence", "evidence_translations")
        return {table: [dict(row) for row in source.execute(f"SELECT * FROM {table} ORDER BY 1, 2")]
                for table in tables}


def merge_review(store, records):
    db = store.db
    documents = {}
    for row in records["documents"]:
        target = db.execute(
            """INSERT INTO documents (sha256, original_name, local_path, title, author, publication_year, source_url, created_at)
               VALUES (:sha256, :original_name, :local_path, :title, :author, :publication_year, :source_url, :created_at)
               ON CONFLICT(sha256) DO UPDATE SET title = coalesce(documents.title, excluded.title),
                   author = coalesce(documents.author, excluded.author),
                   publication_year = coalesce(documents.publication_year, excluded.publication_year),
                   source_url = coalesce(documents.source_url, excluded.source_url),
                   local_path = coalesce(nullif(documents.local_path, ''), excluded.local_path)
               RETURNING document_id""", row,
        ).fetchone()
        documents[row["document_id"]] = target["document_id"]

    parses = {}
    for row in records["document_parses"]:
        target = db.execute(
            """INSERT INTO document_parses (document_id, parsed_at, mineru_version, tier, device, output_dir)
               VALUES (:document_id, :parsed_at, :mineru_version, :tier, :device, :output_dir)
               ON CONFLICT(document_id, parsed_at, tier) DO UPDATE SET output_dir =
                   CASE WHEN document_parses.output_dir LIKE 'published-baseline/%' THEN excluded.output_dir
                        ELSE document_parses.output_dir END
               RETURNING parse_id""", {**row, "document_id": documents[row["document_id"]]},
        ).fetchone()
        parses[row["parse_id"]] = target["parse_id"]
    db.executemany("INSERT INTO document_pages VALUES (?, ?) ON CONFLICT DO NOTHING",
                   ((parses[row["parse_id"]], row["page_number"]) for row in records["document_pages"]))

    evidence = {}
    for row in records["document_evidence"]:
        fields = dict(row)
        old_id = fields.pop("evidence_id")
        fields["parse_id"] = parses[fields["parse_id"]]
        if fields["review_status"] == "verified":
            fields["review_status"] = "approved"
        fields.setdefault("provenance_type", "original_quote" if fields["origin"] == "source_statement" else None)
        existing = db.execute(
            """SELECT evidence_id, review_status, provenance_type FROM document_evidence
               WHERE parse_id = :parse_id AND page_number = :page_number AND class_key = :class_key
                 AND topic = :topic AND excerpt = :excerpt AND content = :content AND origin = :origin""", fields,
        ).fetchone()
        if existing:
            if existing["review_status"] != fields["review_status"] or existing["provenance_type"] != fields["provenance_type"]:
                raise ValueError(f"摘录 {old_id} 在两份库中的审核状态或出处类型不一致，请核对")
            evidence[old_id] = existing["evidence_id"]
        else:
            evidence[old_id] = store.add("document_evidence", **fields)
    for row in records["evidence_translations"]:
        new_id = evidence[row["evidence_id"]]
        translation = {**row, "evidence_id": new_id}
        existing = db.execute("SELECT * FROM evidence_translations WHERE evidence_id = ?", (new_id,)).fetchone()
        if existing and dict(existing) != translation:
            raise ValueError(f"摘录 {new_id} 在两份库中的译文内容或审核状态不一致，请核对")
        if not existing:
            db.execute("INSERT INTO evidence_translations VALUES (:evidence_id, :source_excerpt, :translation, :model_id, :status)",
                       translation)


def migration_counts(db):
    query = """SELECT (SELECT count(*) FROM folio_details) AS folios,
                      (SELECT count(*) FROM botanical_profiles) AS profiles,
                      (SELECT count(*) FROM cultural_entries WHERE folio_position IS NOT NULL) AS culture,
                      (SELECT count(*) FROM cultural_entries WHERE folio_position IS NULL) AS archived_culture,
                      (SELECT count(*) FROM cultural_entries WHERE folio_position IS NOT NULL
                         AND provenance_type = 'original_quote') AS original_quotes,
                      (SELECT count(*) FROM cultural_entries WHERE folio_position IS NOT NULL
                         AND provenance_type = 'editorial_summary') AS editorial_summaries,
                      (SELECT count(*) FROM cultural_entries WHERE folio_position IS NOT NULL
                         AND location_verified = 0) AS locator_warnings,
                      (SELECT count(*) FROM documents) AS documents,
                      (SELECT count(*) FROM document_evidence WHERE review_status = 'approved') AS approved_excerpts,
                      (SELECT count(*) FROM document_evidence WHERE review_status = 'pending') AS pending_excerpts,
                      (SELECT count(*) FROM document_evidence WHERE review_status = 'rejected') AS rejected_excerpts,
                      (SELECT count(*) FROM evidence_translations) AS translations"""
    return dict(db.execute(query).fetchone())


def migrate(database=DEFAULT_DB, folios=DEFAULT_FOLIOS, preview=None):
    if preview is not None and database.resolve() == preview.resolve():
        raise ValueError("主库与旧审核库必须是不同的文件")
    initialize(database)
    with open_store(database) as store:
        store.db.execute("BEGIN IMMEDIATE")
        done = {row["name"] for row in store.rows("SELECT name FROM knowledge_migrations")}
        if FOLIO_MIGRATION not in done:
            store.seed()
            merge_folios(store, read_folios(folios))
            store.db.execute("INSERT INTO knowledge_migrations VALUES (?)", (FOLIO_MIGRATION,))
        if preview is not None and PREVIEW_MIGRATION not in done:
            merge_review(store, legacy_rows(preview))
            store.db.execute("INSERT INTO knowledge_migrations VALUES (?)", (PREVIEW_MIGRATION,))
        elif preview is None and not {PREVIEW_MIGRATION, PUBLIC_REVIEW_MIGRATION} & done:
            baseline = json.loads(PUBLIC_REVIEW_BASELINE.read_text(encoding="utf-8"))
            merge_review(store, baseline)
            store.db.execute("INSERT INTO knowledge_migrations VALUES (?)", (PUBLIC_REVIEW_MIGRATION,))
        if store.db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("合流后发现无效的数据库关联")
        return migration_counts(store.db)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--folios", type=Path, default=DEFAULT_FOLIOS)
    parser.add_argument("--preview-db", type=Path, help="旧审核库；省略时不导入")
    args = parser.parse_args()
    try:
        print(json.dumps(migrate(args.db, args.folios, args.preview_db), ensure_ascii=False, indent=2))
    except (OSError, sqlite3.Error, ValueError, KeyError, IndexError) as exc:
        parser.exit(1, f"知识库合流失败：{exc}\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
