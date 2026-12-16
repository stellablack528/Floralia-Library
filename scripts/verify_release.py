"""Check the public atlas, its offline resources and the folio links."""

import argparse
from collections import Counter
from hashlib import sha256
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import subprocess
import sys
from functools import partial
from threading import Thread
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from culture_scope import REGIONS, outside_scope
from migrate_unified_db import read_folios

SHARD = re.compile(r"detail-(\d\d)-([a-f0-9]{16})\.json")
GROUPS = ("biological_traits", "morphology")


class ShellAssets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = []

    def handle_starttag(self, tag, attributes):
        values = dict(attributes)
        if tag == "script" and "src" in values:
            self.paths.append(values["src"])
        if tag == "link" and values.get("rel") == "stylesheet":
            self.paths.append(values["href"])


def check(condition, message):
    if not condition:
        raise ValueError(message)


def strings(data):
    if isinstance(data, dict):
        for key, value in data.items():
            if not key.endswith("url"):
                yield from strings(value)
    elif isinstance(data, list):
        for value in data:
            yield from strings(value)
    elif isinstance(data, str):
        yield data


def check_link(root, value, external):
    check(isinstance(value, str) and value.strip() and not any(ord(char) < 32 for char in value), f"Invalid link {value!r}")
    url = urlsplit(value)
    if url.scheme or url.netloc:
        check(url.scheme in {"http", "https"} and bool(url.hostname) and not url.username and not url.password, f"Invalid URL {value}")
        external.add(value)
    else:
        path = (root / unquote(url.path).lstrip("/")).resolve()
        check(path.is_relative_to(root) and path.is_file(), f"Missing local asset {value}")


def check_links(root, data, external):
    if isinstance(data, list):
        for item in data:
            check_links(root, item, external)
    if isinstance(data, dict):
        for key, value in data.items():
            asset = key in {"path", "url", "source_url", "license_url"} or (key == "source" and isinstance(value, str))
            if asset and value:
                check_link(root, value, external)
            else:
                check_links(root, value, external)


def verify(root):
    external = set()
    shell = ShellAssets()
    shell.feed((root / "index.html").read_text(encoding="utf-8"))
    for path in [*shell.paths, "sw.js", "assets/plant-placeholder.svg"]:
        check_link(root, path, external)
    folios = read_folios(root / "js/data.js")
    by_key = {row["key"]: row for row in folios}
    check(len(by_key) == len(folios) == 42, "Expected 42 unique curated folios")
    for row in folios:
        check_links(root, row, external)
        for record in row["culture"]:
            check(record["culture_region"] in REGIONS, f"Unexpected cultural region in {row['key']}")
        for record in [*row["culture"], *row.get("published_excerpts", []), row["flower_language"], row["english"]["culture"]]:
            check(not outside_scope(*strings(record)), f"Out-of-scope cultural text in {row['key']}")

    directory = root / "js/taxa"
    manifest = json.loads((directory / "index.json").read_bytes())
    rows, names = manifest["index"], manifest["buckets"]
    check(manifest["schema"] == 1 and len(rows) == 1000 and len(names) == len(set(names)) == 32, "Invalid atlas manifest")
    details = {}
    for number, name in enumerate(names):
        match = SHARD.fullmatch(name)
        check(match and int(match[1]) == number, f"Unexpected shard filename {name}")
        content = (directory / name).read_bytes()
        check(sha256(content).hexdigest()[:16] == match[2], f"Shard hash mismatch {name}")
        for key, detail in json.loads(content).items():
            taxon = re.fullmatch(r"inat-([1-9][0-9]*)", key)
            check(taxon and int(taxon[1]) % 32 == number and key not in details, f"Misplaced or duplicate ID {key}")
            details[key] = detail
    ids = {row["species_id"] for row in rows}
    check(len(ids) == 1000 and ids == details.keys(), "Search and detail IDs differ")
    context_counts = Counter()
    statuses = Counter()
    for row in rows:
        key, status = row["species_id"], row["botany_status"]
        detail = details[key]
        statuses[status] += 1
        check(all(isinstance(row[field], str) and row[field].strip() for field in ("zh_name", "en_name", "latin_name", "family", "genus")), f"Missing taxonomy for {key}")
        check(row.get("page_slug") is None or row["page_slug"] in by_key, f"Broken folio link in {key}")
        check(all(isinstance(detail[field], list) for field in GROUPS), f"Invalid trait panels in {key}")
        check(sum(bool(detail[field]) for field in GROUPS) == {"collected": 2, "partial": 1, "missing": 0, "pending": 0}[status], f"Incorrect coverage flag in {key}")
        check_links(root, detail, external)
        for record in detail["literary_records"]:
            check(record["culture_region"] in REGIONS and not outside_scope(*strings(record)), f"Out-of-scope literature in {key}")
        context = detail.get("literary_context")
        if context is not None:
            relation = context["relation"]
            check(relation in {"genus", "family"} and bool(context["origins"]), f"Invalid cultural relation in {key}")
            for origin in context["origins"]:
                folio = by_key.get(origin["folio_key"])
                check(folio and folio["latin"] == origin["latin_name"], f"Broken cultural origin in {key}")
                label = folio["latin"].split()[0] if relation == "genus" else folio["english"]["family"]
                check(label.casefold() == row[relation].casefold(), f"Mismatched cultural taxonomy in {key}")
        if status == "missing":
            context_counts[context["relation"] if context else "none"] += 1
    return {"folios": len(by_key), "taxa": len(ids), "shards": len(names), "coverage": statuses,
            "empty_profiles_context": context_counts, "external_urls_checked_for_format": len(external)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--browser", action="store_true", help="Also run browser checks with Node and Playwright.")
    args = parser.parse_args()
    try:
        result = verify(args.root.resolve())
    except (ValueError, OSError, TypeError, KeyError, IndexError) as exc:
        parser.exit(1, f"Release check failed: {exc}\n")
    print(json.dumps(result, indent=2))
    if args.browser:
        class QuietHandler(SimpleHTTPRequestHandler):
            extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                              ".js": "text/javascript", ".mjs": "text/javascript", ".wasm": "application/wasm"}

            def log_message(self, *args):
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=args.root)) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                status = subprocess.run(["node", str(ROOT / "tests/check_personal_atlas.cjs"),
                                         f"http://127.0.0.1:{server.server_port}"], cwd=args.root, check=False).returncode
            finally:
                server.shutdown()
                worker.join()
        if status:
            parser.exit(status, "Browser checks failed.\n")


if __name__ == "__main__":
    main()
