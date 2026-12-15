"""Stage literal matches from local, source-attributed literary JSON corpora."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import unicodedata

from culture_scope import REGIONS, outside_scope
from knowledge_store import DEFAULT_DB, ROOT, initialize, open_store
from taxon_knowledge import CATALOG, public_url, seed_taxa


def normalize(text):
    return unicodedata.normalize("NFKC", text).casefold().strip()


def work_passages(work, source, index):
    title = work.get("work_title") or work.get("title") or work.get("rhythmic")
    author = work.get("author") or ("佚名" if work.get("chapter") and work.get("section") else None)
    parts = work.get("passages") or work.get("paragraphs") or work.get("content")
    url = work.get("url") or work.get("source_url") or source
    if not all(isinstance(text, str) and text.strip() for text in (title, author, url)) or not public_url(url):
        return
    if isinstance(parts, str):
        parts = parts.splitlines()
    if not isinstance(parts, list):
        return
    section = " · ".join(work[key] for key in ("chapter", "section") if isinstance(work.get(key), str))
    location = work.get("locator") or section or f"Corpus entry {index}"
    if not isinstance(location, str):
        return
    for number, part in enumerate(parts, 1):
        if isinstance(part, str) and part.strip():
            lang = work.get("language") or ("zh" if re.search(r"[\u3400-\u9fff]", part) else "en")
            yield (url, title.strip(), author.strip(), f"{location} · §{number}", part.strip(), lang)


def term_patterns(rows, aliases):
    terms = defaultdict(set)
    for row in rows:
        key = row["species_id"]
        for name in (row["zh_name"], row["en_name"], *row.get("aliases", []), *aliases.get(key, [])):
            term = normalize(name)
            if len(term) >= 2:
                terms[term].add(key)
    unique = {term: next(iter(keys)) for term, keys in terms.items() if len(keys) == 1}
    zh = [re.escape(term) for term in sorted(unique, key=len, reverse=True) if re.search(r"[\u3400-\u9fff]", term)]
    en = [re.escape(term) for term in sorted(unique, key=len, reverse=True) if not re.search(r"[\u3400-\u9fff]", term)]
    patterns = []
    if zh:
        patterns.append(re.compile("|".join(zh)))
    if en:
        patterns.append(re.compile(r"(?<![\w-])(?:" + "|".join(en) + r")(?![\w-])"))
    return unique, patterns


def match(store, rows, paths, source_urls, aliases, rules, region=None):
    unique, patterns = term_patterns(rows, aliases)
    count = 0
    matched = set()
    filtered = defaultdict(int)
    cues = re.compile(r"\b(?:" + "|".join(map(re.escape, rules["plant_cues_en"])) + r")\b")
    ambiguous = re.compile(r"\b(?:" + "|".join(map(re.escape, rules["ambiguous_en"])) + r")\b")
    blocked = re.compile("|".join(map(re.escape, rules["blocked_phrases"])))
    existing = {tuple(normalize(str(value)) for value in row) for row in store.db.execute(
        "SELECT species_id,work_title,author,excerpt FROM taxon_literary_records")}
    for path, source in zip(paths, source_urls, strict=True):
        corpus = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(corpus, list) or any(not isinstance(work, dict) for work in corpus):
            raise ValueError(f"{path}: expected an array of works.")
        for index, work in enumerate(corpus, 1):
            work_region = work.get("culture_region") or region
            if not work_region and source and source.startswith("https://github.com/chinese-poetry/chinese-poetry/"):
                work_region = "chinese"
            if work_region not in REGIONS or outside_scope(work.get("author"), work.get("title"),
                                                          work.get("work_title"), work.get("collection")):
                filtered["out_of_scope_works"] += 1
                continue
            for passage in work_passages(work, source, index):
                if not isinstance(passage[5], str) or len(passage[4]) > 1400:
                    continue
                if outside_scope(passage[4]):
                    filtered["out_of_scope_passages"] += 1
                    continue
                line = normalize(passage[4])
                # For an indexed entry, the printed plant heading is the subject.
                # Keep the original paragraph around it when scoring context.
                heading = work.get("plant_heading")
                search_limit = len(line)
                if isinstance(heading, str) and heading.strip():
                    label = normalize(heading)
                    if not line.startswith(label + "\n"):
                        continue
                    search_limit = len(label)
                exclusions = [hit.span() for hit in blocked.finditer(line)]
                hits = {}
                for pattern in patterns:
                    for hit in pattern.finditer(line, 0, search_limit):
                        if search_limit != len(line) and (hit.start() or hit.end() != search_limit):
                            continue
                        if any(hit.start() < end and start < hit.end() for start, end in exclusions):
                            filtered["excluded_phrases"] += 1
                            continue
                        before = line[max(0, hit.start() - 48):hit.start()]
                        after = line[hit.end():hit.end() + 48]
                        context = before + " " + after
                        term = hit.group()
                        english = not re.search(r"[\u3400-\u9fff]", term)
                        score = len(set(cues.findall(context))) if english else sum(cue in context for cue in rules["plant_cues_zh"])
                        if english and ambiguous.search(term) and score == 0:
                            filtered["ambiguous_english"] += 1
                            continue
                        hits[term] = max(hits.get(term, 0), score)
                for term, score in sorted(hits.items(), key=lambda item: (-item[1], -len(item[0]), item[0])):
                    key = unique[term]
                    matched.add(key)
                    fingerprint = tuple(normalize(value) for value in (key, passage[1], passage[2], passage[4]))
                    if fingerprint in existing:
                        filtered["duplicates"] += 1
                        continue
                    cursor = store.db.execute("""INSERT INTO taxon_literary_records
                        (species_id,work_url,work_title,author,locator,excerpt,language,matched_term,culture_region,match_score)
                        VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT(species_id,work_url,locator) DO NOTHING""",
                        (key, *passage, term, work_region, score))
                    count += cursor.rowcount
                    if cursor.rowcount:
                        existing.add(fingerprint)
    return {"new_candidates": count, "matched_species": len(matched), "filters": dict(filtered)}


def review_batch(store, path):
    decisions = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(decisions, list) or not decisions:
        raise ValueError("Expected a nonempty list of reviewed candidates.")
    for entry in decisions:
        status, key, url, locator = (entry[name] for name in ("status", "species_id", "work_url", "locator"))
        evidence = {name: entry[name] for name in ("source_url", "source_locator", "note_zh", "note_en")}
        if (status not in ("approved", "pending", "rejected")
                or any(not isinstance(value, str) or not value.strip() for value in evidence.values())
                or not public_url(evidence["source_url"])):
            raise ValueError(f"Invalid review: {key} {locator}")
        result = store.db.execute("""UPDATE taxon_literary_records SET review_status=?, review_details_json=?
            WHERE species_id=? AND work_url=? AND locator=?""",
            (status, json.dumps(evidence, ensure_ascii=False), key, url, locator))
        if result.rowcount != 1:
            raise ValueError(f"Candidate not found: {key} {locator}")
    return {"reviewed": len(decisions)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpora", type=Path, nargs="*")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--catalog", type=Path, default=CATALOG)
    parser.add_argument("--source-url", action="append", default=[], help="One attribution URL per JSON file, in order.")
    parser.add_argument("--aliases", type=Path, help="JSON object from species IDs to lists of exact aliases.")
    parser.add_argument("--review", nargs=4, metavar=("ID", "URL", "LOCATOR", "STATUS"))
    parser.add_argument("--review-file", type=Path)
    parser.add_argument("--region", choices=sorted(REGIONS), help="Default region for works without a region.")
    parser.add_argument("--rules", type=Path, default=ROOT / "data/taxa/literature_rules.json")
    args = parser.parse_args()
    if args.review and args.review_file:
        parser.error("Use either --review or --review-file.")
    initialize(args.db)
    with open_store(args.db) as store:
        if args.review_file:
            result = review_batch(store, args.review_file)
        elif args.review:
            key, url, locator, status = args.review
            if status not in ("approved", "rejected"):
                parser.error("Review status must be approved or rejected.")
            result = store.db.execute("""UPDATE taxon_literary_records SET review_status=?
                WHERE species_id=? AND work_url=? AND locator=?""", (status, key, url, locator))
            if not result.rowcount:
                parser.error("No candidate matches that species, URL and locator.")
            result = {"review_status": status, "species_id": key}
        else:
            if not args.corpora or args.source_url and len(args.source_url) != len(args.corpora):
                parser.error("Pass corpora and either no --source-url or one per corpus.")
            rows = seed_taxa(store.db, args.catalog)
            aliases = json.loads(args.aliases.read_text(encoding="utf-8-sig")) if args.aliases else {}
            if not isinstance(aliases, dict) or any(not isinstance(names, list) or any(
                    not isinstance(name, str) or not name.strip() for name in names) for names in aliases.values()):
                parser.error("Aliases must map species IDs to lists of nonempty names.")
            rules = json.loads(args.rules.read_text(encoding="utf-8-sig"))
            keys = ("blocked_phrases", "plant_cues_zh", "plant_cues_en", "ambiguous_en")
            if any(not isinstance(rules.get(key), list) or not rules[key] or
                   any(not isinstance(term, str) or not term.strip() for term in rules[key]) for key in keys):
                parser.error("Literature rules must contain nonempty lists of terms.")
            result = match(store, rows, args.corpora, args.source_url or [None] * len(args.corpora), aliases, rules, args.region)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
