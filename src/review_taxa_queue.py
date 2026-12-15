"""Export and import explicit human selections for the Tang and Gutenberg queue."""

import argparse
import json
from pathlib import Path
import sqlite3
from urllib.parse import unquote, urlsplit

from culture_scope import outside_scope
from knowledge_store import DEFAULT_DB, ROOT, open_store
from match_taxa_literature import review_batch
from sync_web_cards import publish, write_atomic
from taxon_knowledge import public_url


DEFAULT_QUEUE = ROOT / "data/processed/literature-review.html"
TEMPLATE = Path(__file__).with_name("taxa_review_template.html")
GUTENBERG_EDITIONS = {"31591", "40040"}


def review_collection(url):
    source = urlsplit(url)
    path = unquote(source.path)
    if (source.hostname == "github.com" and path.startswith("/chinese-poetry/chinese-poetry/blob/")
            and "/全唐诗/poet.tang." in path and path.endswith(".json")):
        return "全唐诗"
    if source.hostname == "www.gutenberg.org" and path.startswith("/ebooks/") and path[8:] in GUTENBERG_EDITIONS:
        return "Project Gutenberg"
    return None


def export_queue(store, output):
    entries = []
    for row in store.rows("""SELECT r.species_id, p.zh_name, p.latin_name, r.work_url, r.work_title,
                                    r.author, r.locator, r.excerpt, r.language, r.matched_term,
                                    r.culture_region, r.match_score
                             FROM taxon_literary_records r JOIN taxon_profiles p USING (species_id)
                             WHERE r.review_status='pending'
                             ORDER BY r.match_score DESC, r.work_title, r.locator, r.species_id, r.work_url"""):
        collection = review_collection(row["work_url"])
        if collection and not outside_scope(row["work_title"], row["author"], row["excerpt"]):
            entries.append({**row, "collection": collection})
    # A corpus passage must be data even if it contains an HTML closing tag.
    payload = json.dumps(entries, ensure_ascii=False).replace("<", "\\u003c")
    output.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(output, TEMPLATE.read_text(encoding="utf-8").replace("<!-- REVIEW_DATA -->", payload))
    return {"candidates": len(entries), "collections": {
        name: sum(entry["collection"] == name for entry in entries)
        for name in ("全唐诗", "Project Gutenberg")}, "path": str(output)}


def apply_queue(store, decisions_file):
    items = json.loads(decisions_file.read_text(encoding="utf-8-sig"))
    if not isinstance(items, list) or not items:
        raise ValueError("未选择需要通过的候选。")
    store.db.execute("BEGIN IMMEDIATE")
    seen = set()
    for entry in items:
        identity = tuple(entry[field] for field in ("species_id", "work_url", "locator"))
        if (identity in seen or entry["status"] != "approved" or not review_collection(identity[1])
                or not public_url(entry["source_url"]) or outside_scope(entry["source_locator"], entry["note_zh"], entry["note_en"])):
            raise ValueError(f"无效或重复的审核选择 {identity!r}")
        seen.add(identity)
        row = store.db.execute("""SELECT review_status,work_title,author,excerpt,review_details_json
            FROM taxon_literary_records WHERE species_id=? AND work_url=? AND locator=?""", identity).fetchone()
        if not row or outside_scope(row["work_title"], row["author"], row["excerpt"]):
            raise ValueError(f"候选不存在或出处超出收录范围 {identity!r}")
        if row["review_status"] == "approved":
            notes = {key: entry[key] for key in ("source_url", "source_locator", "note_zh", "note_en")}
            if json.loads(row["review_details_json"] or "null") != notes:
                raise ValueError(f"候选已由另一轮审核处理 {identity!r}")
        elif row["review_status"] != "pending":
            raise ValueError(f"候选已离开待审队列 {identity!r}")
    return review_batch(store, decisions_file)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    actions = parser.add_subparsers(dest="action", required=True)
    exporter = actions.add_parser("export")
    exporter.add_argument("--output", type=Path, default=DEFAULT_QUEUE)
    importer = actions.add_parser("apply")
    importer.add_argument("decisions", type=Path)
    importer.add_argument("--publish", action="store_true")
    importer.add_argument("--site-output", type=Path, default=ROOT / "js/data.js")
    args = parser.parse_args()
    try:
        with open_store(args.db) as store:
            result = export_queue(store, args.output) if args.action == "export" else apply_queue(store, args.decisions)
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        parser.exit(1, f"审校操作失败。{error}\n")
    if args.action == "apply" and args.publish:
        try:
            args.site_output.parent.mkdir(parents=True, exist_ok=True)
            result["publication"] = publish(args.db, args.site_output)
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
            parser.exit(1, f"所选审核已保存。分片发布失败，可修复后重新运行发布。{error}\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
