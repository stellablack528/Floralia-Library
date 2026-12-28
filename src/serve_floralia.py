"""Serve the Floralia Web client and local photo recognition on loopback."""

import argparse
import base64
import hashlib
import io
import json
import logging
import mimetypes
import sqlite3
from contextlib import contextmanager
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qs, unquote, urlsplit

import torch

from bioclip_gallery import (DEFAULT_CACHE, DEFAULT_ENCODER, DEFAULT_GALLERY, DEFAULT_INDEX, REFERENCE_PATH,
                             ReferenceGallery, arbitrate_reference, reference_decision)
from curate_catalog import stage_taxon
from document_import import MAX_PDF_BYTES, DocumentImports, ImportBusy
from document_translation import DEFAULT_PORT, MAX_TRANSLATION, MODEL as TRANSLATION_MODEL, TranslationError
from document_translation import translate, translation_available
from floralia_model import MAX_UPLOAD_BYTES, ROOT, InvalidPhoto, grad_cam, identify, load_model, model_identity
from knowledge_store import DEFAULT_DB, EvidenceCitationError, open_store
from migrate_unified_db import DEFAULT_PREVIEW, migrate, read_folios
from sync_web_cards import CatalogValidationError, publish
from taxa_previews import TaxonPreviews
from taxon_knowledge import seed_published_atlas
from taxa_text_index import DEFAULT_TAXA_INDEX, DEFAULT_TAXA_ROUTING, TaxaTextIndex, load_taxa_routing


MARKER = "<!-- floralia-local-model -->"
EVIDENCE_PATH = "/api/evidence/"
IMPORT_PATH = "/api/document-imports"
BIOCLIP_PATH = "/api/bioclip"
PUBLISH_PATH = "/api/admin/publish"
TAXON_PREVIEW = "/api/taxon/preview"
TAXON_PHOTO = "/api/taxon/photo/"
TAXON_IMAGE_PROXY = "/api/taxon/image-proxy"
TAXON_DRAFTS = "/api/taxon/drafts"
BROWSER_MODELS = ROOT / "models/browser-trial"
BROWSER_ASSETS = {
    "bloom25.json": "application/json",
    "bloom25.onnx": "application/octet-stream",
    "runtime/dist/ort.wasm.min.mjs": "text/javascript",
    "runtime/dist/ort-wasm-simd-threaded.mjs": "text/javascript",
    "runtime/dist/ort-wasm-simd-threaded.wasm": "application/wasm",
}
DEFAULT_ROUTING = ROOT / "config/routing.json"
CPU_THREADS = 4
INFERENCE_LOCK = Lock()


class InferenceBusy(RuntimeError):
    pass


@contextmanager
def inference_slot():
    if not INFERENCE_LOCK.acquire(timeout=4):
        raise InferenceBusy("本机识花正在处理其他照片，请稍后重试。")
    try:
        yield
    finally:
        INFERENCE_LOCK.release()


def load_routing(path, overrides=None):
    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    keys = {"bloom_route_min", "T_abs", "T_margin"}
    if not isinstance(raw, dict) or raw.keys() != keys:
        raise ValueError("routing.json must contain bloom_route_min, T_abs and T_margin.")
    thresholds = {**raw, **(overrides or {})}
    if any(type(score) not in (int, float) or not 0 <= score <= 1 for score in thresholds.values()):
        raise ValueError("Routing thresholds must be finite numbers between 0 and 1.")
    return thresholds


def png_data_uri(image):
    with io.BytesIO() as buffer:
        image.save(buffer, "PNG")
        return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def evidence_version(record):
    return hashlib.sha256(json.dumps(record, sort_keys=True).encode("utf-8")).hexdigest()


def handler_for(web, model, classes, port, knowledge_db=DEFAULT_DB, translation_port=DEFAULT_PORT,
                gallery=None, gallery_unavailable=False, routing=None, catalog_index=None, taxa=None):
    routing = load_routing(DEFAULT_ROUTING) if routing is None else routing
    index = (web / "index.html").read_text(encoding="utf-8")
    if index.count(MARKER) != 1:
        raise ValueError("Local model configuration marker is missing from index.html.")
    model_id, model_name = model_identity(classes) if model is not None else ("bioclip-atlas", "BioCLIP 图鉴识花")
    config = {"name": model_name, "maxBytes": MAX_UPLOAD_BYTES, "bioclipOnly": model is None,
              "classKeys": [flower["key"] for flower in classes]}
    config["referenceGallery"] = gallery is not None or gallery_unavailable
    config["browserOnnx"] = all((BROWSER_MODELS / name).is_file() for name in BROWSER_ASSETS)
    config["referenceKeys"] = sorted({row["page_slug"] for row in gallery.rows if row.get("page_slug")}) if gallery else []
    catalog_names = ({row["scientific_name"].casefold(): row["page_slug"] for row in gallery.rows if row.get("page_slug")}
                     if gallery else {})
    scope_size = len(set(config["classKeys"][:25] if config["browserOnnx"] else config["classKeys"])
                     | set(config["referenceKeys"]))
    page = index.replace(MARKER, f"<script>window.FF_LOCAL_MODEL = {json.dumps(config)};</script>").encode("utf-8")
    translation_lock = Lock()
    publish_lock = Lock()
    imports = DocumentImports(knowledge_db)
    previews = TaxonPreviews()
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    allowed_origins = {f"http://{host}" for host in allowed_hosts}
    def known_folio(class_key):
        with open_store(knowledge_db) as store:
            return store.has_folio(class_key)

    class Handler(BaseHTTPRequestHandler):
        def reply(self, code, body, content_type):
            self.response_started = True
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def json_reply(self, code, value):
            if code < 400:
                response = {"ok": True, "data": value, "error": None}
            else:
                message = value.get("error") or HTTPStatus(code).phrase
                response = {"ok": False, "data": None, "error": {"code": code, "message": message}}
            self.reply(code, json.dumps(response, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def api_request(self):
            path = unquote(getattr(self, "path", "")).partition("?")[0]
            return path == "/api" or path.startswith("/api/")

        def send_error(self, code, message=None, explain=None):
            if self.api_request():
                self.json_reply(code, {"error": message})
            else:
                super().send_error(code, message, explain)

        def dispatch(self, handler):
            self.response_started = False
            try:
                handler()
            except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
                return
            except Exception:
                logging.exception("Local request failed")
                if not self.response_started:
                    self.send_error(500)

        def get_health(self):
            self.json_reply(200, {
                "status": "ok" if gallery else "degraded",
                "scope_count": scope_size,
                "index_digest": gallery.digest if gallery else None,
                "indexed_species_count": len(gallery.groups) if gallery else 0,
                "indexed_reference_count": len(gallery.rows) if gallery else 0,
                "taxa_species_count": len(taxa.rows) if taxa else 0,
                "taxa_routing": taxa.routing if taxa else None,
                "bioclip_query_backend": gallery.encoder.query_backend if gallery else None,
                "routing": routing,
                "cpu_threads": torch.get_num_threads(),
                "modules": {"grad_cam": model is not None, "browser_onnx": config["browserOnnx"],
                            "bioclip": gallery is not None,
                            "open_taxa": taxa is not None,
                            "bioclip_multimodal": gallery is not None and gallery.text_vectors is not None,
                            "translation": translation_available(translation_port)},
            })

        def reference_result(self, raw):
            if gallery is None:
                return {"reference_unavailable": True}
            with inference_slot(), gallery.lock:
                vector = gallery.encode_query(raw)
                candidates = gallery.search(vector)
                broad = taxa.search(vector) if taxa else None
                paired = taxa.comparison_score(candidates[0]["scientific_name"], vector) if taxa and candidates else None
                result = arbitrate_reference(candidates, routing, broad, paired,
                                             taxa.routing.get("override_margin") if taxa else None,
                                             taxa.routing.get("override_min", taxa.routing["confirm_min"]) if taxa else -1)
            for candidate in result.get("taxa_candidates", []):
                candidate["page_slug"] = catalog_names.get(candidate["latin_name"].casefold())
            return {"reference_candidates": candidates, "reference_min_score": routing["T_abs"],
                    "scope_count": scope_size, **result}

        def taxon_preview(self, query):
            species_id = parse_qs(query).get("species_id", [""])[0]
            with open_store(knowledge_db) as store:
                taxon_id = store.taxon_number(species_id)
            if taxon_id is None and taxa and species_id in taxa.by_id:
                taxon_id = taxa.by_id[species_id]["taxon_id"]
            if taxon_id is None:
                self.send_error(404, "找不到这个广谱植物条目。")
                return
            photos = []
            for cached in previews.get(taxon_id):
                path = cached["url"].removeprefix(TAXON_PHOTO)
                folder, _, filename = path.partition("/")
                if folder == str(taxon_id) and filename.endswith(".jpg") and filename[:-4].isascii() and filename[:-4].isdecimal():
                    query = f"taxon_id={folder}&photo_id={filename[:-4]}"
                    photos.append({**cached, "url": f"{TAXON_IMAGE_PROXY}?{query}"})
            self.json_reply(200, {"species_id": species_id, "photos": photos})

        def taxon_draft(self, origin):
            if origin != f"http://{self.headers.get('Host')}":
                self.send_error(403, "请从本机网页收录植物草稿。")
                return
            size = self.headers.get("Content-Length", "")
            if not size.isascii() or not size.isdecimal() or len(size) > 4 or not 1 <= int(size) <= 1024:
                self.send_error(400, "请输入有效的植物编号。")
                return
            if self.headers.get_content_type() != "application/json":
                self.send_error(415, "请使用 JSON 提交植物编号。")
                return
            self.connection.settimeout(5)
            try:
                body = json.loads(self.rfile.read(int(size)))
                species_id = body.get("species_id") if isinstance(body, dict) else None
            except (ValueError, TimeoutError):
                self.send_error(400, "植物草稿请求格式无效。")
                return
            row = taxa.by_id.get(species_id) if taxa and isinstance(species_id, str) else None
            if row is None:
                self.send_error(404, "找不到这个广谱植物条目。")
                return
            existing_key = catalog_names.get(row["latin_name"].casefold())
            if existing_key:
                self.json_reply(200, {"status": "published", "key": existing_key, "created": False})
                return
            with open_store(knowledge_db) as store:
                result = stage_taxon(store, row)
            self.json_reply(201 if result["created"] else 200, result)

        def import_pdf(self, query):
            options = parse_qs(query)
            size = self.headers.get("Content-Length", "")
            if not size.isascii() or not size.isdecimal() or len(size) > 9 or int(size) < 5:
                self.json_reply(400, {"error": "请选择一份 PDF 文件。"})
                return
            if int(size) > MAX_PDF_BYTES:
                self.json_reply(413, {"error": "请选择不超过 40 MB 的 PDF。"})
                return
            if self.headers.get_content_type() != "application/pdf":
                self.json_reply(415, {"error": "请选择 PDF 文件。"})
                return
            filename, page, tier = (options.get(key, [""])[0] for key in ("filename", "page", "tier"))
            if (not filename.casefold().endswith(".pdf") or len(filename) > 240
                    or any(char in filename for char in "/\\") or not filename.isprintable()
                    or not page.isascii() or not page.isdecimal() or len(page) > 5 or not 1 <= int(page) <= 10000
                    or tier not in ("flash", "basic")):
                self.json_reply(400, {"error": "请填写有效的 PDF 文件名、页码和解析方式。"})
                return
            self.connection.settimeout(15)
            try:
                job = imports.submit(self.rfile, int(size), filename, int(page), tier)
            except ImportBusy as exc:
                self.json_reply(429, {"error": str(exc)})
                return
            except ValueError as exc:
                self.json_reply(400, {"error": str(exc)})
                return
            except OSError:
                self.json_reply(503, {"error": "暂时无法接收上传，请重试。"})
                return
            self.json_reply(202, {"job": job})

        def save_import(self, job):
            length = self.headers.get("Content-Length", "")
            if (self.headers.get_content_type() != "application/json" or not length.isascii()
                    or not length.isdecimal() or len(length) > 5 or not 0 < int(length) <= 32768):
                self.json_reply(400, {"error": "摘录数据格式有误。"})
                return
            self.connection.settimeout(15)
            try:
                raw = self.rfile.read(int(length))
                payload = json.loads(raw)
                keys = ("class_key", "topic", "excerpt", "summary", "source_url")
                if (len(raw) != int(length) or not isinstance(payload, dict)
                        or any(not isinstance(payload.get(key), str) for key in keys)):
                    raise ValueError("请填写摘录资料。")
                class_key, *fields = (payload[key].strip() for key in keys)
                if not known_folio(class_key):
                    raise ValueError("请选择有效的花卉书页。")
                result = imports.save(job, class_key, *fields)
            except (json.JSONDecodeError, UnicodeError, TimeoutError):
                self.json_reply(400, {"error": "摘录数据格式有误。"})
                return
            except ValueError as exc:
                self.json_reply(400, {"error": str(exc)})
                return
            except sqlite3.Error:
                logging.exception("Could not save imported excerpt")
                self.json_reply(503, {"error": "暂时无法将摘录入库。"})
                return
            self.json_reply(200, result)

        def get_evidence(self, class_key, query):
            if not known_folio(class_key):
                self.json_reply(404, {"error": "找不到这页花卉资料。"})
                return
            status = parse_qs(query, keep_blank_values=True).get("status", ["approved"])
            if status == ["verified"]:
                status = ["approved"]
            if status not in (["approved"], ["pending"], ["translations"]):
                self.json_reply(400, {"error": "请选择有效的审核状态。"})
                return
            try:
                records = []
                if knowledge_db.is_file():
                    with open_store(knowledge_db) as store:
                        records = store.source_evidence(class_key, status[0])
                if status != ["approved"]:
                    records = [{**record, "version": evidence_version(record)} for record in records]
            except (sqlite3.Error, ValueError):
                logging.exception("Could not read the knowledge database")
                self.json_reply(503, {"error": "暂时无法读取文献证据。"})
                return
            self.json_reply(200, {"records": records})

        def evidence_request(self, class_key):
            if self.headers.get("Origin") != f"http://{self.headers.get('Host')}":
                self.json_reply(403, {"error": "审核只能在本机书页发起。"})
                return
            if not known_folio(class_key):
                self.json_reply(404, {"error": "找不到这页花卉资料。"})
                return
            length = self.headers.get("Content-Length", "")
            if (self.headers.get_content_type() != "application/json" or not length.isascii()
                    or not length.isdecimal() or len(length) > 5 or not 0 < int(length) <= 16384):
                self.json_reply(400, {"error": "审核请求格式有误。"})
                return
            self.connection.settimeout(15)
            try:
                raw = self.rfile.read(int(length))
                if len(raw) != int(length):
                    raise ValueError
                payload = json.loads(raw)
                if not isinstance(payload, dict):
                    raise ValueError
                record_id = payload.get("evidence_id")
                if type(record_id) is not int or not 0 < record_id < 2**63:
                    raise ValueError
            except (TimeoutError, ValueError):
                self.json_reply(400, {"error": "审核请求格式有误。"})
                return
            return payload

        def review_evidence(self, class_key):
            payload = self.evidence_request(class_key)
            if payload is None:
                return
            record_id, decision, version = (payload.get(key) for key in ("evidence_id", "decision", "version"))
            if decision == "verified":
                decision = "approved"
            title = payload.get("title", "")
            if (decision not in ("approved", "rejected") or not isinstance(version, str) or len(version) != 64
                    or not isinstance(title, str) or len(title.strip()) > 300):
                self.json_reply(400, {"error": "审核请求格式有误。"})
                return

            try:
                with open_store(knowledge_db) as store:
                    # Check the displayed version and write the decision in one transaction.
                    store.db.execute("BEGIN IMMEDIATE")
                    matching = next((record for record in store.source_evidence(class_key, "pending")
                                     if record["evidence_id"] == record_id), None)
                    updated = matching is not None and evidence_version(matching) == version
                    if updated:
                        if decision == "approved" and not (matching["title"] or "").strip() and title.strip():
                            store.update("documents", matching["document_id"], title=title.strip())
                        store.update("document_evidence", record_id, review_status=decision)
            except EvidenceCitationError as exc:
                self.json_reply(422, {"error": str(exc)})
                return
            except (sqlite3.Error, ValueError):
                logging.exception("Could not save the evidence review")
                self.json_reply(503, {"error": "暂时无法保存审核结果。"})
                return
            if not updated:
                self.json_reply(409, {"error": "这条摘录已更新，请重新读取后核对。"})
                return
            self.json_reply(200, {"evidence_id": record_id, "review_status": decision})

        def publish_catalog(self):
            if self.headers.get("Origin") != f"http://{self.headers.get('Host')}":
                self.json_reply(403, {"error": "请从本机审核页面发起发布。"})
                return
            try:
                with publish_lock:
                    result = publish(knowledge_db, web / "js/data.js", catalog_index, assets_root=web)
            except CatalogValidationError as exc:
                self.json_reply(422, {"error": str(exc)})
                return
            except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
                logging.exception("Could not publish the SQLite catalog")
                self.json_reply(503, {"error": "暂时无法发布书页，请检查本机知识库和索引。"})
                return
            self.json_reply(200, result)

        def translate_evidence(self, class_key):
            payload = self.evidence_request(class_key)
            if payload is None:
                return
            record_id = payload["evidence_id"]
            if not translation_lock.acquire(blocking=False):
                self.json_reply(429, {"error": "翻译服务正在处理另一条摘录，请稍后再试。"})
                return
            try:
                with open_store(knowledge_db) as store:
                    target = store.translation_target(class_key, record_id)
                if target is None:
                    self.json_reply(404, {"error": "找不到可翻译的原文摘录。"})
                    return
                if target["status"] in ("pending", "verified"):
                    self.json_reply(200, {"status": target["status"]})
                    return
                excerpt = target["excerpt"]
                draft = translate(excerpt, translation_port)
                with open_store(knowledge_db) as store:
                    store.db.execute("BEGIN IMMEDIATE")
                    current = store.translation_target(class_key, record_id)
                    if not current or current["excerpt"] != excerpt:
                        self.json_reply(409, {"error": "原文已更新，请重新读取后翻译。"})
                        return
                    store.save_translation_draft(record_id, excerpt, draft, TRANSLATION_MODEL)
                    status = store.translation_target(class_key, record_id)["status"]
                self.json_reply(200, {"status": status})
            except TranslationError as exc:
                self.json_reply(503, {"error": str(exc)})
            except (sqlite3.Error, ValueError):
                logging.exception("Could not save translation draft")
                self.json_reply(503, {"error": "暂时无法保存译文。"})
            finally:
                translation_lock.release()

        def review_translation(self, class_key):
            payload = self.evidence_request(class_key)
            if payload is None:
                return
            record_id, decision, version = (payload.get(key) for key in ("evidence_id", "decision", "version"))
            translation = payload.get("translation")
            if (decision not in ("verified", "rejected") or not isinstance(version, str) or len(version) != 64
                    or (decision == "verified" and
                        (not isinstance(translation, str) or not 0 < len(translation.strip()) <= MAX_TRANSLATION))):
                self.json_reply(400, {"error": "请选择审核结果，通过时请保留译文。"})
                return
            try:
                with open_store(knowledge_db) as store:
                    store.db.execute("BEGIN IMMEDIATE")
                    row = next((item for item in store.source_evidence(class_key, "translations")
                                if item["evidence_id"] == record_id), None)
                    valid = row is not None and evidence_version(row) == version
                    if valid:
                        text = translation.strip() if decision == "verified" else None
                        store.review_translation(record_id, decision, text)
            except (sqlite3.Error, ValueError):
                logging.exception("Could not save translation review")
                self.json_reply(503, {"error": "暂时无法保存译文审核结果。"})
                return
            if not valid:
                self.json_reply(409, {"error": "原文或译文已更新，请重新核对。"})
                return
            self.json_reply(200, {"status": decision})

        def do_GET(self):
            self.dispatch(self.get)

        def get(self):
            if self.headers.get("Host") not in allowed_hosts:
                self.json_reply(403, {"error": "识别服务仅限本机访问。"})
                return
            route = urlsplit(self.path)
            path = unquote(route.path)
            if path in {"/", "/index.html"}:
                self.reply(200, page, "text/html; charset=utf-8")
                return
            if path == "/api/model":
                self.json_reply(200, {"model_id": model_id, "model_name": model_name, "class_count": len(classes)})
                return
            if path == "/api/health":
                self.get_health()
                return
            if path == TAXON_PREVIEW:
                self.taxon_preview(route.query)
                return
            if path == TAXON_IMAGE_PROXY or path.startswith(TAXON_PHOTO):
                try:
                    if path == TAXON_IMAGE_PROXY:
                        ids = parse_qs(route.query)
                        name = f"{ids.get('taxon_id', [''])[0]}/{ids.get('photo_id', [''])[0]}.jpg"
                    else:
                        name = path.removeprefix(TAXON_PHOTO)
                    photo = previews.photo(name)
                except FileNotFoundError:
                    self.send_error(404)
                else:
                    self.reply(200, photo, "image/jpeg")
                return
            if path.startswith("/models/browser-trial/"):
                name = path.removeprefix("/models/browser-trial/")
                asset = BROWSER_MODELS / name
                if name in BROWSER_ASSETS and asset.is_file():
                    self.reply(200, asset.read_bytes(), BROWSER_ASSETS[name])
                else:
                    self.send_error(404)
                return
            if path.startswith(REFERENCE_PATH):
                try:
                    reference = gallery.image(path.removeprefix(REFERENCE_PATH)) if gallery is not None else None
                except (OSError, ValueError, KeyError):
                    logging.exception("Could not read BioCLIP reference image")
                    reference = None
                if reference is None:
                    self.send_error(404)
                else:
                    self.reply(200, *reference)
                return
            if path.startswith(EVIDENCE_PATH):
                self.get_evidence(path.removeprefix(EVIDENCE_PATH), route.query)
                return
            if path.startswith(IMPORT_PATH + "/"):
                job = imports.status(path.removeprefix(IMPORT_PATH + "/"))
                if job is None:
                    self.json_reply(404, {"error": "解析预览已过期，请重新上传。"})
                else:
                    self.json_reply(200, job)
                return
            if path == "/sw.js" and (web / "sw.js").is_file():
                self.reply(200, (web / "sw.js").read_bytes(), "text/javascript; charset=utf-8")
                return
            if path == "/manifest.webmanifest" and (web / "manifest.webmanifest").is_file():
                self.reply(200, (web / "manifest.webmanifest").read_bytes(), "application/manifest+json")
                return
            parts = path.removeprefix("/").split("/")
            if not parts or parts[0] not in {"assets", "css", "js"} or any(not p or p in {".", ".."} or "\\" in p or ":" in p for p in parts):
                self.send_error(404)
                return
            asset_root = (web / parts[0]).resolve()
            local = web.joinpath(*parts).resolve()
            if not local.is_relative_to(asset_root) or not local.is_file():
                self.send_error(404)
                return
            kind = mimetypes.guess_type(local.name)[0] or "application/octet-stream"
            if local.suffix == ".js":
                kind = "text/javascript; charset=utf-8"
            self.reply(200, local.read_bytes(), kind)

        def do_POST(self):
            self.dispatch(self.post)

        def post(self):
            route = urlsplit(self.path)
            evidence_path = unquote(route.path)
            import_path = evidence_path == IMPORT_PATH or evidence_path.startswith(IMPORT_PATH + "/")
            if (route.path not in {"/api/identify", "/api/grad-cam", BIOCLIP_PATH, PUBLISH_PATH, TAXON_DRAFTS}
                    and not evidence_path.startswith(EVIDENCE_PATH) and not import_path):
                self.send_error(404)
                return
            origin = self.headers.get("Origin")
            if self.headers.get("Host") not in allowed_hosts or (origin and origin not in allowed_origins):
                self.json_reply(403, {"error": "识别服务仅限本机访问。"})
                return
            if route.path == PUBLISH_PATH:
                self.publish_catalog()
                return
            if route.path == TAXON_DRAFTS:
                self.taxon_draft(origin)
                return
            if import_path:
                if origin != f"http://{self.headers.get('Host')}":
                    self.json_reply(403, {"error": "请从本机网页提交 PDF。"})
                elif evidence_path == IMPORT_PATH:
                    self.import_pdf(route.query)
                else:
                    job, _, action = evidence_path.removeprefix(IMPORT_PATH + "/").partition("/")
                    if action == "evidence":
                        self.save_import(job)
                    else:
                        self.json_reply(404, {"error": "找不到此操作。"})
                return
            if evidence_path.startswith(EVIDENCE_PATH):
                key, _, action = evidence_path.removeprefix(EVIDENCE_PATH).partition("/")
                actions = {"": self.review_evidence, "translate": self.translate_evidence,
                           "review-translation": self.review_translation}
                if action in actions:
                    actions[action](key)
                else:
                    self.json_reply(404, {"error": "找不到此操作。"})
                return
            if model is None and route.path != BIOCLIP_PATH:
                self.json_reply(503, {"error": "此服务使用 BioCLIP 图鉴识花。Bloom 与热力图需要另行配置权重。"})
                return
            size = self.headers.get("Content-Length", "")
            if not size.isascii() or not size.isdecimal() or len(size) > 9 or int(size) == 0:
                self.json_reply(400, {"error": "请选择一张照片。"})
                return
            if int(size) > MAX_UPLOAD_BYTES:
                self.json_reply(413, {"error": "请选择一张不超过 10 MB 的照片。"})
                return
            if self.headers.get_content_type() not in {"image/jpeg", "image/png", "image/webp"}:
                self.json_reply(415, {"error": "请选择 JPG、PNG 或 WebP 照片。"})
                return
            class_id = None
            if route.path == "/api/grad-cam":
                target = parse_qs(route.query, keep_blank_values=True).get("class_id", [])
                if len(target) != 1 or target[0] not in {str(i) for i in range(len(classes))}:
                    self.json_reply(400, {"error": "请选择有效的解释类别。"})
                    return
                class_id = int(target[0])
            self.connection.settimeout(15)
            reference_only = route.path == BIOCLIP_PATH
            try:
                raw = self.rfile.read(int(size))
                if len(raw) != int(size):
                    raise InvalidPhoto("照片上传未完成，请重试。")
                if reference_only:
                    result = self.reference_result(raw)
                else:
                    with inference_slot():
                        if class_id is None:
                            result = identify(raw, model, classes)
                        else:
                            crop, overlay = grad_cam(raw, model, class_id)
                if class_id is not None:
                    result = {"model_id": model_id, "class_id": class_id, "name_zh": classes[class_id]["name_zh"],
                              "input_image": png_data_uri(crop), "overlay_image": png_data_uri(overlay)}
            except TimeoutError:
                self.json_reply(408, {"error": "读取照片超时，请重试。"})
                return
            except InvalidPhoto as exc:
                self.json_reply(400, {"error": str(exc)})
                return
            except InferenceBusy as exc:
                self.json_reply(429, {"error": str(exc)})
                return
            except RuntimeError:
                logging.exception("Local model request failed for %s", route.path)
                if reference_only:
                    self.json_reply(503, {"error": "本机 BioCLIP 图库暂不可用。"})
                    return
                message = "本次热力图生成失败，请重试。" if class_id is not None else "本次识别失败，请重试。"
                self.json_reply(500, {"error": message})
                return
            except (OSError, ValueError, KeyError, ImportError):
                if not reference_only:
                    raise
                logging.exception("BioCLIP reference matching unavailable")
                self.json_reply(503, {"error": "本机 BioCLIP 图库暂不可用。"})
                return
            if reference_only:
                if result.get("reference_unavailable"):
                    self.json_reply(503, {"error": "本机 BioCLIP 图库暂不可用。"})
                else:
                    self.json_reply(200, result)
                return
            if class_id is None and parse_qs(route.query).get("bloom_only") != ["1"] and (gallery or gallery_unavailable):
                try:
                    result.update(self.reference_result(raw))
                except (OSError, ValueError, KeyError, RuntimeError, ImportError):
                    logging.exception("BioCLIP reference matching unavailable")
                    result["reference_unavailable"] = True
            self.json_reply(200, result)

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--bioclip-only", action="store_true", help="Run the 42/1,000-species BioCLIP pipeline without a Bloom checkpoint.")
    parser.add_argument("--require-atlas", action="store_true", help="Exit if the full BioCLIP atlas cannot be loaded.")
    parser.add_argument("--knowledge-db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--translation-port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--bioclip-gallery", type=Path, default=DEFAULT_GALLERY)
    parser.add_argument("--bioclip-index", "--bioclip-cache", type=Path, help="BioCLIP JSON index metadata")
    parser.add_argument("--bioclip-encoder", type=Path, default=DEFAULT_ENCODER)
    parser.add_argument("--routing", type=Path, default=DEFAULT_ROUTING)
    parser.add_argument("--taxa-index", type=Path, default=DEFAULT_TAXA_INDEX)
    parser.add_argument("--taxa-routing", type=Path, default=DEFAULT_TAXA_ROUTING)
    parser.add_argument("--bioclip-min-score", type=float)
    parser.add_argument("--bloom-route-min", type=float)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("端口应在 1 到 65535 之间。")
    if not 1 <= args.translation_port <= 65535 or args.translation_port == args.port:
        parser.error("翻译服务需要独立的有效端口。")
    try:
        overrides = {key: value for key, value in {"T_abs": args.bioclip_min_score,
                                                   "bloom_route_min": args.bloom_route_min}.items() if value is not None}
        routing = load_routing(args.routing, overrides)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    torch.set_num_threads(CPU_THREADS)
    torch.set_num_interop_threads(1)
    web = ROOT / "web" if (ROOT / "web/index.html").is_file() else ROOT
    try:
        model, classes = (None, []) if args.bioclip_only else load_model(args.checkpoint)
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        parser.exit(1, f"Bloom 权重无法加载。请检查 best.pt 与 best.sha256，或以 --bioclip-only 启动。{exc}\n")
    preview = (DEFAULT_PREVIEW if args.knowledge_db.resolve() == DEFAULT_DB.resolve() and DEFAULT_PREVIEW.is_file()
               else None)
    migrate(args.knowledge_db, web / "js/data.js", preview)
    with open_store(args.knowledge_db) as store:
        seed_published_atlas(store.db, web / "js/taxa")
    gallery = None
    taxa = None
    gallery_unavailable = False
    index = args.bioclip_index or (DEFAULT_INDEX if DEFAULT_INDEX.is_file() else DEFAULT_CACHE)
    if index.suffix == ".npz" and index.with_suffix(".json").is_file():
        index = index.with_suffix(".json")
    if args.bioclip_index or index.is_file():
        try:
            gallery = ReferenceGallery(args.bioclip_gallery, index, args.bioclip_encoder)
            gallery.prepare()
            print(f"BioCLIP index loaded: {len(gallery.rows)} reference photos", flush=True)
        except (OSError, ValueError, KeyError, TypeError, RuntimeError, ImportError) as exc:
            logging.warning("BioCLIP index unavailable at startup: %s", exc)
            gallery = None
            gallery_unavailable = True
    if gallery and args.taxa_index.is_file():
        try:
            taxa = TaxaTextIndex(args.taxa_index, gallery.encoder.fingerprint, load_taxa_routing(args.taxa_routing))
            if taxa.routing.get("override_margin") is not None:
                try:
                    taxa.prepare_comparison(gallery, read_folios(web / "js/data.js"))
                except (OSError, ValueError, KeyError, RuntimeError, ImportError) as exc:
                    logging.warning("Some curated text comparisons are unavailable: %s", exc)
            print(f"BioCLIP text index loaded: {len(taxa.rows)} plant species", flush=True)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            logging.warning("BioCLIP text index unavailable at startup: %s", exc)
    if (args.require_atlas or args.bioclip_only) and (gallery is None or taxa is None or len(taxa.rows) != 1000
                                                    or len({row["page_slug"] for row in gallery.rows}) != 42):
        parser.exit(1, "本机完整服务需要 42 类馆藏索引和 1,000 种广谱索引。请检查编码器文件并重建索引。\n")
    try:
        with ThreadingHTTPServer(("127.0.0.1", args.port),
                                 handler_for(web, model, classes, args.port, args.knowledge_db,
                                             args.translation_port, gallery, gallery_unavailable, routing,
                                             index if index.suffix == ".json" else None, taxa)) as server:
            name = model_identity(classes)[1] if model is not None else "Floralia BioCLIP 图鉴识花"
            print(f"{name} · http://127.0.0.1:{args.port}/", flush=True)
            server.serve_forever()
    except OSError as exc:
        parser.exit(1, f"无法启动本机服务。请检查端口 {args.port} 是否可用，或通过 --port 更换端口。{exc}\n")
    except KeyboardInterrupt:
        print("Floralia 服务已停止。")


if __name__ == "__main__":
    main()
