"""Serve the browser trial and its static assets on the loopback interface."""

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class BrowserTrialHandler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                      ".mjs": "text/javascript", ".wasm": "application/wasm", ".webmanifest": "application/manifest+json"}

    def send_head(self):
        file = Path(self.translate_path(self.path)).resolve()
        if file == ROOT:
            file = ROOT / "index.html"
        if not file.is_relative_to(ROOT):
            self.send_error(404)
            return None
        relative = file.relative_to(ROOT).as_posix()
        if file.is_file() and (relative in {"index.html", "demo.html", "sw.js", "manifest.webmanifest",
                                           "models/browser-trial/bloom25.json", "models/browser-trial/bloom25.onnx"}
                               or relative.startswith(("assets/", "css/", "js/", "docs/screenshots/", "models/browser-trial/runtime/dist/",
                                                       "models/browser-trial/fixtures/"))):
            return super().send_head()
        self.send_error(404)
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8515)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), partial(BrowserTrialHandler, directory=ROOT)) as server:
        print(f"Browser trial: http://127.0.0.1:{args.port}/#/identify", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
