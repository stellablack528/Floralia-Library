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
        self.version = None
        self.social = {}

    def handle_starttag(self, tag, attributes):
        values = dict(attributes)
        if tag == "meta" and values.get("name") == "floralia-version":
            self.version = values.get("content")
        if tag == "meta":
            key = values.get("property") or values.get("name", "")
            if key.startswith(("og:", "twitter:")):
                self.social[key] = values.get("content")
        if tag == "script" and "src" in values:
            self.paths.append(values["src"])
        if tag == "link" and values.get("rel") in {"stylesheet", "manifest", "icon", "apple-touch-icon"}:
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
    worker_version = re.search(r'^const version = "([^"]+)";$', (root / "sw.js").read_text(encoding="utf-8"), re.M)
    check(worker_version and worker_version[1] == shell.version, "Page and Service Worker versions differ")
    for key in ("og:title", "og:description", "og:url", "og:image", "twitter:card"):
        check(shell.social.get(key), f"Missing social metadata: {key}")
    for key in ("og:url", "og:image"):
        check(urlsplit(shell.social[key]).scheme == "https", f"Expected a public HTTPS address for {key}")
        check_link(root, shell.social[key], external)
    app_manifest = json.loads((root / "manifest.webmanifest").read_bytes())
    check(app_manifest["display"] == "standalone" and app_manifest["scope"] == "./"
          and app_manifest["start_url"] == "./#/identify", "Incorrect PWA launch scope")
    sizes = set()
    for icon in app_manifest["icons"]:
        check_link(root, icon["src"], external)
        header = (root / icon["src"]).read_bytes()[:24]
        size = tuple(int.from_bytes(header[offset:offset+4], "big") for offset in (16, 20))
        check(header.startswith(b"\x89PNG\r\n\x1a\n") and icon["sizes"] == f"{size[0]}x{size[1]}",
              f"Invalid PNG app icon {icon['src']}")
        sizes.add(icon["sizes"])
    check({"192x192", "512x512"} <= sizes, "Missing Android icon sizes")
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
    parser.add_argument("--beta", action="store_true", help="Run the beta mobile viewport checks with a local Bloom model.")
    parser.add_argument("--pages", action="store_true", help="Run the Chrome Pages check under /Floralia-Library/.")
    parser.add_argument("--screenshots", action="store_true", help="Refresh the three README images during the Pages check.")
    args = parser.parse_args()
    if args.screenshots and not args.pages:
        parser.error("--screenshots requires --pages")
    if args.pages and (args.beta or args.browser):
        parser.error("--pages uses a separate static-only server. Run it separately from --browser and --beta.")
    try:
        result = verify(args.root.resolve())
    except (ValueError, OSError, TypeError, KeyError, IndexError) as exc:
        parser.exit(1, f"Release check failed: {exc}\n")
    print(json.dumps(result, indent=2))
    if args.browser or args.beta or args.pages:
        class QuietHandler(SimpleHTTPRequestHandler):
            extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                              ".js": "text/javascript", ".mjs": "text/javascript", ".wasm": "application/wasm",
                              ".webmanifest": "application/manifest+json"}
            next_worker = False
            prefix = "/Floralia-Library/" if args.pages else "/"

            def translate_path(self, path):
                return super().translate_path("/" + path[len(self.prefix):])

            def send_head(self):
                path = urlsplit(self.path).path
                if args.pages:
                    relative = path.removeprefix(self.prefix)
                    public = relative in {"", "index.html", "manifest.webmanifest", "sw.js"} or relative.startswith(("assets/", "css/", "js/"))
                    if not path.startswith(self.prefix) or not public or ".." in unquote(relative).split("/"):
                        self.send_error(404)
                        return None
                return super().send_head()

            def do_POST(self):
                if args.beta and self.path == "/__beta__/next-worker":
                    QuietHandler.next_worker = True
                    self.send_response(204)
                    self.end_headers()
                    return
                self.send_error(404)

            def do_GET(self):
                if args.beta and self.path == "/sw.js" and self.next_worker:
                    script = (args.root / "sw.js").read_bytes()
                    script = re.sub(rb'const version = "([^"]+)";', rb'const version = "\1-test";', script, count=1)
                    self.send_response(200)
                    self.send_header("Content-Type", "text/javascript")
                    self.send_header("Content-Length", str(len(script)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(script)
                    return
                super().do_GET()

            def log_message(self, *args):
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=args.root)) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                tests = ["check_pages.cjs"] if args.pages else [
                    name for enabled, name in ((args.browser, "check_personal_atlas.cjs"), (args.beta, "check_beta.cjs")) if enabled]
                base = f"http://127.0.0.1:{server.server_port}" + ("/Floralia-Library/" if args.pages else "")
                for name in tests:
                    command = ["node", str(ROOT / "tests" / name), base]
                    if args.screenshots:
                        command.append("--screenshots")
                    status = subprocess.run(command, cwd=args.root, check=False).returncode
                    if status:
                        break
            finally:
                server.shutdown()
                worker.join()
        if status:
            parser.exit(status, "Browser checks failed.\n")


if __name__ == "__main__":
    main()
