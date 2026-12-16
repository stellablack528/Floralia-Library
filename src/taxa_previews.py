"""Cache licensed iNaturalist comparison photos by taxon ID."""

import io
import json
import logging
import re
from threading import Lock
from time import time
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from PIL import Image

from bioclip_gallery import ROOT


CACHE = ROOT / "data/raw/taxa-previews"
TTL_SECONDS = 24 * 60 * 60
RETRY_SECONDS = 5 * 60
MAX_THUMBNAIL_BYTES = 512 * 1024
LICENSES = {
    "cc0": "https://creativecommons.org/publicdomain/zero/1.0/",
    **{code: f"https://creativecommons.org/licenses/{code.removeprefix('cc-')}/4.0/"
       for code in ("cc-by", "cc-by-sa", "cc-by-nc", "cc-by-nc-sa")},
}
USER_AGENT = "Floralia-Library/1.0 (https://github.com/stellablack528/Floralia-Library)"


class FixedPhotoHosts(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None  # Both source hosts are specified by the application.


OPENER = build_opener(FixedPhotoHosts())


def read_url(url, limit):
    with OPENER.open(Request(url, headers={"User-Agent": USER_AGENT}), timeout=4) as response:
        blob = response.read(limit + 1)
    if len(blob) > limit:
        raise ValueError("iNaturalist response is too large.")
    return blob


class TaxonPreviews:
    def __init__(self, cache=CACHE):
        self.cache = cache
        self.lock = Lock()
        self.retry_after = {}

    def photo(self, name):
        if not re.fullmatch(r"[1-9][0-9]{0,11}/[1-9][0-9]{0,11}\.jpg", name):
            raise FileNotFoundError(name)
        with (self.cache / name).open("rb") as image:
            blob = image.read(MAX_THUMBNAIL_BYTES + 1)
        if len(blob) > MAX_THUMBNAIL_BYTES or not blob.startswith(b"\xff\xd8"):
            raise FileNotFoundError(name)
        return blob

    def get(self, taxon_id):
        folder = self.cache / str(taxon_id)
        metadata = folder / "photos.json"
        with self.lock:
            try:
                cached = json.loads(metadata.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                cached = {}
            if cached.get("expires", 0) > time() or self.retry_after.get(taxon_id, 0) > time():
                return cached.get("photos", [])
            if len(self.retry_after) >= 1000:
                self.retry_after = {key: expiry for key, expiry in self.retry_after.items() if expiry > time()}
            try:
                photos = self.fetch(taxon_id, folder)
                folder.mkdir(parents=True, exist_ok=True)
                ttl = TTL_SECONDS if photos else RETRY_SECONDS
                temp = metadata.with_suffix(".tmp")
                temp.write_text(json.dumps({"expires": time() + ttl, "photos": photos}, ensure_ascii=False),
                                encoding="utf-8")
                temp.replace(metadata)
                return photos
            except (OSError, ValueError) as exc:
                logging.warning("Could not refresh iNaturalist previews for taxon %s: %s", taxon_id, exc)
                self.retry_after[taxon_id] = time() + RETRY_SECONDS
                return cached.get("photos", [])

    def fetch(self, taxon_id, folder):
        filters = {"taxon_id": taxon_id, "quality_grade": "research", "per_page": 8}
        endpoint = "https://api.inaturalist.org/v1/observations?"
        try:
            query = urlencode({**filters, "photo_license": ",".join(LICENSES)})
            observations = json.loads(read_url(endpoint + query, 2 * 1024**2))
        except (OSError, ValueError):
            # Recheck quality, exact taxon and license locally for either response.
            observations = json.loads(read_url(endpoint + urlencode(filters), 2 * 1024**2))
        items, photographers = [], set()
        for record in observations.get("results", []):
            if ((record.get("taxon") or {}).get("id") != taxon_id or record.get("quality_grade") != "research"
                    or type(record.get("id")) is not int):
                continue
            user = (record.get("user") or {}).get("id")
            if user is None or user in photographers:
                continue
            for photo in record.get("photos", []):
                code, number = photo.get("license_code"), photo.get("id")
                credit = (photo.get("attribution") or "").strip()
                if code not in LICENSES or type(number) is not int or number < 1 or not credit:
                    continue
                raw_url = f"https://inaturalist-open-data.s3.amazonaws.com/photos/{number}/small.jpg"
                try:
                    blob = read_url(raw_url, MAX_THUMBNAIL_BYTES)
                    with Image.open(io.BytesIO(blob)) as image:
                        if image.format != "JPEG" or min(image.size) < 1 or max(image.size) > 512:
                            continue
                        image.verify()
                except (OSError, ValueError):
                    continue
                folder.mkdir(parents=True, exist_ok=True)
                target = folder / f"{number}.jpg"
                temp = target.with_suffix(".tmp")
                temp.write_bytes(blob)
                temp.replace(target)
                items.append({"url": f"/api/taxon/photo/{taxon_id}/{number}.jpg",
                              "source": f"https://www.inaturalist.org/observations/{record['id']}",
                              "attribution": credit, "license": code.upper(), "license_url": LICENSES[code]})
                photographers.add(user)
                break
            if len(items) == 2:
                break
        return items
