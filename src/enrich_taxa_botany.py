"""Collect source-backed bilingual traits in resumable, per-species transactions."""

import argparse
from collections import Counter
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from http.client import RemoteDisconnected
from random import uniform
from time import sleep
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen

from knowledge_store import DEFAULT_DB, ROOT, initialize, open_store
from sync_web_cards import write_atomic
from taxon_knowledge import CATALOG, GROUPS, seed_taxa

CACHE = ROOT / "data/raw/taxa-botany"
USER_AGENT = "FloraliaLibrary/1.0 (https://github.com/stellablack528/Floralia-Library)"
RETRYABLE = {408, 429, 500, 502, 503, 504}


def wikimedia_request(url, retries=2):
    for attempt in range(retries + 1):
        try:
            return urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=10)
        except HTTPError as exc:
            if exc.code not in RETRYABLE or attempt == retries:
                raise
            raw = exc.headers.get("Retry-After", "")
            pause = float(raw) if raw.isdecimal() else 0
            if raw and not pause:
                from datetime import datetime, timezone
                from email.utils import parsedate_to_datetime
                try:
                    pause = (parsedate_to_datetime(raw) - datetime.now(timezone.utc)).total_seconds()
                except (TypeError, ValueError, OverflowError):
                    pass
        except (OSError, RemoteDisconnected):
            if attempt == retries:
                raise
            pause = 0
        sleep(max(pause, 2**attempt + uniform(0, 0.25)))


def api_json(host, **params):
    query = urlencode({**params, "format": "json"})
    with wikimedia_request(f"https://{host}/w/api.php?{query}") as response:
        return json.load(response)

LIFE = {
    "herbaceous perennial": "多年生草本", "perennial herb": "多年生草本",
    "perennial herbaceous plant": "多年生草本", "herbaceous annual": "一年生草本",
    "annual herb": "一年生草本", "annual plant": "一年生植物", "biennial plant": "二年生植物",
    "biennial herb": "二年生草本", "deciduous shrub": "落叶灌木", "evergreen shrub": "常绿灌木",
    "evergreen perennial": "常绿多年生植物", "perennial plant": "多年生植物",
    "deciduous tree": "落叶乔木", "evergreen tree": "常绿乔木",
    "herbaceous vine": "草质藤本", "woody vine": "木质藤本", "climbing plant": "攀援植物",
    "succulent plant": "多肉植物", "small tree": "小乔木", "subshrub": "亚灌木",
    "hemiepiphyte": "半附生植物", "epiphyte": "附生植物",
    "perennial grass": "多年生禾草", "annual grass": "一年生禾草",
    "shrub": "灌木", "tree": "乔木", "vine": "藤本", "cactus": "仙人掌类植物",
}
COLORS = {"white": "白色", "greenish-white": "绿白色", "pink": "粉色", "red": "红色",
          "orange": "橙色", "yellow": "黄色", "blue": "蓝色", "purple": "紫色",
          "cream": "乳白色", "violet": "紫罗兰色", "magenta": "品红色", "lavender": "淡紫色"}
SHAPES = {"bell-shaped": "钟形", "trumpet-shaped": "喇叭形", "funnel-shaped": "漏斗形",
          "tubular": "管状", "star-shaped": "星形", "cup-shaped": "杯形", "saucer-shaped": "碟形"}
LEAVES = {"heart-shaped": "心形", "lance-shaped": "披针形", "lanceolate": "披针形",
          "oval": "椭圆形", "ovate": "卵形", "elliptic": "椭圆形", "linear": "线形",
          "lobed": "具裂片", "serrated": "具锯齿", "fenestrated": "具孔洞", "fenestrate": "具孔洞",
          "pinnate": "羽状", "palmate": "掌状", "succulent": "肉质"}
CLUSTERS = {"umbels": "伞形花序", "racemes": "总状花序", "panicles": "圆锥花序",
            "spikes": "穗状花序", "corymbs": "伞房花序", "flower heads": "头状花序"}
LIGHT = {"full sun": "全日照", "partial shade": "半阴", "part shade": "半阴",
         "bright indirect light": "明亮散射光", "filtered sunlight": "过滤日光", "full shade": "全阴"}
HABIT = {"well-drained soil": "排水良好的土壤", "moist soil": "湿润土壤",
         "acidic soil": "酸性土壤", "sandy soil": "沙质土壤", "rocky slopes": "岩石坡地"}
PLACES = {"South Africa": "南非", "Southern Africa": "非洲南部", "South America": "南美洲",
          "North America": "北美洲", "Central America": "中美洲", "Europe": "欧洲", "Africa": "非洲",
          "Asia": "亚洲", "East Asia": "东亚", "Southeast Asia": "东南亚", "East Africa": "东非",
          "Mediterranean region": "地中海地区", "China": "中国", "Japan": "日本", "Korea": "朝鲜半岛",
          "Mexico": "墨西哥", "Guatemala": "危地马拉", "Panama": "巴拿马", "Eswatini": "斯威士兰",
          "Argentina": "阿根廷", "Brazil": "巴西",
          "Chile": "智利", "Peru": "秘鲁", "India": "印度", "Australia": "澳大利亚",
          "New Zealand": "新西兰", "Madagascar": "马达加斯加", "Taiwan": "台湾",
          "Himalayas": "喜马拉雅地区", "Caribbean": "加勒比地区", "western Asia": "西亚",
          "eastern Asia": "东亚", "western Europe": "西欧", "eastern Europe": "东欧",
          "southern Europe": "南欧", "southwestern China": "中国西南部",
          "southern China": "中国南部", "southern Mexico": "墨西哥南部",
          "tropical America": "美洲热带地区", "tropical Africa": "非洲热带地区",
          "tropical Asia": "亚洲热带地区", "western North America": "北美洲西部",
          "eastern North America": "北美洲东部", "southeastern United States": "美国东南部",
          "United States": "美国", "Canada": "加拿大"}
SEASONS = {"spring": "春季", "summer": "夏季", "autumn": "秋季", "fall": "秋季", "winter": "冬季",
           **{month: f"{i}月" for i, month in enumerate(
               "january february march april may june july august september october november december".split(), 1)}}
COLORS_PATTERN = "|".join(map(re.escape, COLORS))
COUNT = dict(zip("one two three four five six seven eight nine ten".split(), range(1, 11)))


class Paragraphs(HTMLParser):
    def __init__(self, botanical_only=False):
        super().__init__()
        self.paragraphs = []
        self.current = None
        self.botanical_only = botanical_only
        self.heading = None
        self.sections = {}

    def handle_starttag(self, tag, attrs):
        if tag in ("h2", "h3", "h4", "h5", "h6"):
            self.heading = (int(tag[1]), [])
        if tag == "p":
            self.current = []

    def handle_endtag(self, tag):
        if self.heading and tag == f"h{self.heading[0]}":
            level, label = self.heading
            self.sections = {rank: text for rank, text in self.sections.items() if rank < level}
            self.sections[level] = "".join(label)
            self.heading = None
        if tag == "p" and self.current is not None:
            paragraph = re.sub(r"\[\s*\d+\s*\]", "", "".join(self.current))
            if paragraph.strip() and (not self.botanical_only or self.botanical_section()):
                self.paragraphs.append(" ".join(paragraph.split()))
            self.current = None

    def handle_data(self, data):
        if self.heading:
            self.heading[1].append(data)
        if self.current is not None:
            self.current.append(data)

    def botanical_section(self):
        sections = " ".join(self.sections.values())
        if re.search(r"文化|民俗|風俗|风俗|歷史|历史|象徵|象征|花語|花语|名稱|名称|藥用|药用|用途", sections):
            return False
        return not sections or bool(re.search(r"形態|形态|特徵|特征|生物|生態|生态|習性|习性|分布|分佈|花期|原產|原产", sections))


def fetch_article(latin):
    segment = quote(latin.replace(" ", "_"))
    url = "https://en.wikipedia.org/wiki/" + segment
    try:
        return fetch_html(latin, url)
    except (OSError, ValueError):
        # The Action API is an independent path when the article endpoint is unreachable.
        query = urlencode({"action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1,
                           "redirects": 1, "titles": latin, "format": "json", "formatversion": 2})
        with wikimedia_request("https://en.wikipedia.org/w/api.php?" + query) as response:
            page, = json.load(response)["query"]["pages"]
        text = page.get("extract", "")
        matched = re.search(r"(?<!\w)" + re.escape(latin) + r"(?!\w)", text[:750], re.I)
        return {"source": url, "paragraphs": text.splitlines() if matched else []}


def fetch_html(latin, url, *, identified=False):
    try:
        with wikimedia_request(url) as response:
            source = response.geturl()
            if urlsplit(source).hostname != urlsplit(url).hostname:
                raise ValueError("Unexpected Wikipedia redirect.")
            raw = response.read(4 * 1024**2 + 1)
    except HTTPError as exc:
        if exc.code == 404:
            return {"source": url, "paragraphs": []}
        raise
    if len(raw) > 4 * 1024**2:
        raise ValueError("Wikipedia article too large.")
    parser = Paragraphs(botanical_only=urlsplit(source).hostname == "zh.wikipedia.org")
    parser.feed(raw.decode("utf-8"))
    paras = parser.paragraphs
    # A redirected genus or disambiguation page does not establish species identity.
    if not identified and not re.search(r"(?<!\w)" + re.escape(latin) + r"(?!\w)", " ".join(paras[:4]), re.I):
        paras = []
    return {"source": source, "paragraphs": paras}


def translated_terms(text, dictionary):
    options = "|".join(map(re.escape, sorted(dictionary, key=len, reverse=True)))
    lookup = {key.casefold(): value for key, value in dictionary.items()}
    found = dict.fromkeys(match.group().casefold() for match in re.finditer(rf"\b(?:{options})\b", text, re.I))
    return [lookup[key] for key in found], list(found)


def facts(paragraphs):
    lead = " ".join(paragraphs[:5])
    text = " ".join(paragraphs[:35])
    found = {}

    def collect(field, contexts, dictionary):
        zh, en = translated_terms(" ".join(contexts), dictionary)
        if zh:
            found[field] = ("、".join(zh), ", ".join(en))

    lines = re.split(r"(?<=[.!?])\s+(?=[A-Z(])", text)
    forms = [match.group(1) for match in re.finditer(
        r"\b(?:is|as|are) (?:an? )?([^.;]{1,90})", lead, re.I)
        if not re.search(r"species of|genus of|family of|used as|resemble", match.group(1), re.I)]
    zh, en = translated_terms(" ".join(forms), LIFE)
    if zh:
        best = max(range(len(en)), key=lambda index: len(en[index]))
        found["life_form"] = (zh[best], en[best])
    without_notes = re.sub(r"\([^()]{1,100}\)", "", lead)
    for native in re.findall(r"\bnative to (.{3,130}?)(?:[.;()]|, (?:where|but|and (?:is|has))|$)", without_notes, re.I):
        native = re.sub(r"^(?:tropical forests of|woodland habitats in)\s+", "", native, flags=re.I).strip()
        native = " ".join(re.sub(r",\s+south to\s+", " to ", native, flags=re.I).split())
        zh, en = translated_terms(native, PLACES)
        if found.get("native_range") is None and zh:
            remainder = re.sub(r"\b(?:and|the|from|to|of)\b|[,–—\s-]", "", native, flags=re.I)
            for name in sorted(en, key=len, reverse=True):
                remainder = re.sub(re.escape(name.replace(" ", "")), "", remainder, flags=re.I)
            if not remainder:
                found["native_range"] = (("至" if " to " in native.lower() else "、").join(zh), native)
    flowering = [match.group() for line in lines for match in re.finditer(
        r"\b(?:flowers?|flowering|blooms?|blooming)\s+(?:occurs?\s+)?(?:in|from|during|throughout|between)\s+[^.,;]{3,55}",
        line, re.I)]
    collect("flowering_period", flowering, SEASONS)
    cultivation = [line for line in lines if re.search(r"\b(?:prefers?|thrives?|requires?|grows? (?:best|well))\b", line, re.I)
                   and not re.search(r"\b(?:rarely|avoid\w*|intoleran\w*|never|cannot|too much)\b|\bnot\b", line, re.I)]
    lighting = [match.group() for line in cultivation for match in re.finditer(
        r"\b(?:prefers?|requires?|thrives? in|grows? (?:best|well) in)\s+[^.;()]{1,55}", line, re.I)]
    collect("light", lighting, LIGHT)
    collect("growth_habit", cultivation, HABIT)
    zones = re.search(r"\b(?:USDA (?:plant )?(?:hardiness )?|US hardiness )zones?\s+(\d{1,2}[ab]?(?:\s*(?:to|[–-])\s*\d{1,2}[ab]?)?)", text, re.I)
    if zones:
        found["cold_hardiness"] = (f"美国农业部耐寒区 {zones[1]}", f"USDA hardiness zone {zones[1]}")
    flowers = [line for line in lines if re.search(r"\b(?:flowers?|blossoms?)\b", line, re.I)]
    stem = r"(?:flowers?|blossoms?)"
    color_phrases = [match.group() for line in flowers for match in re.finditer(
        rf"\b(?:{stem}(?: (?:are|is|can be|vary from|range from))? (?:bright |pale |deep |light )?(?:{COLORS_PATTERN})(?:[ ,]+(?:and |or |to )?(?:{COLORS_PATTERN}))*|(?:{COLORS_PATTERN})(?:[ ,]+(?:and |or |to )?(?:{COLORS_PATTERN}))* {stem})\b", line, re.I)]
    collect("flower_color", color_phrases, COLORS)
    shapes = "|".join(map(re.escape, SHAPES))
    collect("flower_shape", [match.group() for line in flowers for match in re.finditer(
        rf"\b(?:(?:{shapes}) {stem}|{stem} (?:are|is) (?:{shapes}))\b", line, re.I)], SHAPES)
    collect("inflorescence", flowers, CLUSTERS)
    leaves = [match.group() for line in lines for match in re.finditer(
        r"\b(?:leaves|leaf|foliage)\b[^;.!?]{0,55}|\b[\w-]+(?: and [\w-]+)? leaves\b", line, re.I)]
    collect("leaf_shape", leaves, LEAVES)
    petals = re.search(r"\b(\d+|" + "|".join(COUNT) + r")\s+petals\b", " ".join(flowers), re.I)
    if petals:
        value = COUNT.get(petals[1].lower(), petals[1])
        found["petals"] = (f"{value} 枚花瓣", f"{value} petals")
    stature = [line for line in lines if not re.search(
        r"\b(?:leaves|flowers?|petals?|stems?|inflorescen\w*)\s+(?:can |may )?(?:grow|reach|stand|are|is)\b", line, re.I)]
    height = re.search(r"\b(?:grows?|reaches?|growing|can reach|stands?|growing to)\s+(?:to\s+)?"
                       r"((?:up to |about )?\d+(?:\.\d+)?(?:\s*(?:to|[–−-])\s*\d+(?:\.\d+)?)?)\s*"
                       r"(cm|m|metres?|centimetres?|feet|foot|ft)\b\s*(?:\([^)]*\)\s*)?(?:tall|high|in height)\b",
                       " ".join(stature), re.I)
    if height:
        captured = height[1].replace("up to ", "最高 ").replace("about ", "约 ")
        unit = height[2].lower()
        zh_unit = "厘米" if unit == "cm" or unit.startswith("centi") else "英尺" if unit in ("ft", "foot", "feet") else "米"
        found["height"] = (f"{captured} {zh_unit}", f"{height[1]} {unit}")
    return found


def collect_one(row, cache, *, offline, refresh, delay):
    entry = cache / f"{row['species_id']}.json"
    if entry.is_file() and (offline or not refresh):
        return json.loads(entry.read_text(encoding="utf-8"))
    if offline:
        return None
    sleep(delay)
    article = fetch_article(row["latin_name"])
    write_atomic(entry, json.dumps(article, ensure_ascii=False))
    return article


ZH_TRAITS = {
    "life_form": {"多年生草本": "herbaceous perennial", "一年生草本": "annual herb",
                  "常綠灌木": "evergreen shrub", "落葉灌木": "deciduous shrub",
                  "常綠喬木": "evergreen tree", "落葉喬木": "deciduous tree",
                  "常绿灌木": "evergreen shrub", "落叶灌木": "deciduous shrub",
                  "常绿乔木": "evergreen tree", "落叶乔木": "deciduous tree"},
    "leaf_shape": {"披針形": "lanceolate", "披针形": "lanceolate", "心形": "heart-shaped", "卵形": "ovate",
                   "橢圓形": "elliptic", "椭圆形": "elliptic", "長圓形": "oblong", "长圆形": "oblong"},
    "inflorescence": {"圓錐花序": "panicle", "圆锥花序": "panicle", "總狀花序": "raceme", "总状花序": "raceme",
                      "頭狀花序": "head", "头状花序": "head", "傘形花序": "umbel", "伞形花序": "umbel"},
}


def chinese_facts(paragraphs):
    result = {}
    clauses = re.split(r"[。；;\n]", "\n".join(paragraphs[:35]))
    for clause in clauses:
        if re.search(r"近緣|近缘|別種|别种|不同於|不同于|詩|诗|典故|傳說|传说|花語|花语|象徵|象征|習俗|习俗|文化", clause):
            continue
        for field, words in ZH_TRAITS.items():
            phrase = clause
            if field == "leaf_shape":
                leaf = re.search(r"(?:葉片|叶片|葉|叶)[^，,。]{0,22}", clause)
                if not leaf:
                    continue
                phrase = leaf.group()
            match = next(((zh, en) for zh, en in words.items() if zh in phrase), None)
            if match and field not in result:
                result[field] = match
        months = re.search(r"花期(?:為|为|在|：|:)?\s*(\d{1,2})(?:\s*月?\s*[至到–—－-]\s*(\d{1,2}))?\s*月", clause)
        if months and "flowering_period" not in result:
            first, last = months.groups()
            if 1 <= int(first) <= 12 and (last is None or 1 <= int(last) <= 12):
                result["flowering_period"] = (
                    f"{first}–{last} 月（来源记录）" if last else f"{first} 月（来源记录）",
                    f"Months {first}–{last}, as recorded by the source" if last else f"Month {first}, as recorded by the source")
        origin = re.search(r"(?:原產|原产)(?:於|于)?\s*([^，,。；]{1,25})", clause)
        if origin:
            for en, zh in PLACES.items():
                if origin[1].strip() == zh:
                    result.setdefault("native_range", (zh, en))
    return result


def chinese_article(row, english_source):
    latin = row["latin_name"]
    page_title = urlsplit(english_source).path.rsplit("/", 1)[-1] if english_source else ""
    from urllib.parse import unquote
    try:
        response = api_json("en.wikipedia.org", action="query", prop="langlinks|pageprops", lllang="zh",
                            redirects=1, titles=unquote(page_title).replace("_", " ") or latin, formatversion=2)
    except (OSError, ValueError):
        response = {}
    pages = response.get("query", {}).get("pages", [])
    page = pages[0] if pages else {}
    identifier = page.get("pageprops", {}).get("wikibase_item")
    zh = next((link["title"] for link in page.get("langlinks", [])), None)
    matched_taxon = False
    structured = {}
    if identifier:
        response = api_json("www.wikidata.org", action="wbgetentities", ids=identifier, props="claims|sitelinks")
        entity = response.get("entities", {}).get(identifier, {})
        claims = entity.get("claims", {})
        names = [claim.get("mainsnak", {}).get("datavalue", {}).get("value") for claim in claims.get("P225", [])]
        matched_taxon = latin in names
        if matched_taxon:
            if not zh:
                zh = entity.get("sitelinks", {}).get("zhwiki", {}).get("title")
            heights = [claim for claim in claims.get("P2048", []) if claim.get("rank") != "deprecated"
                       and claim.get("references") and not claim.get("qualifiers")]
            if len(heights) == 1:
                value = heights[0].get("mainsnak", {}).get("datavalue", {}).get("value", {})
                amount = value.get("amount", "").lstrip("+")
                unit = value.get("unit", "").rsplit("/", 1)[-1]
                if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", amount) and unit in ("Q11573", "Q174728"):
                    zh_unit, en_unit = ("米", "m") if unit == "Q11573" else ("厘米", "cm")
                    structured["height"] = (f"{amount} {zh_unit}", f"{amount} {en_unit}",
                                            f"https://www.wikidata.org/wiki/{identifier}#P2048",
                                            f"Wikidata · {latin}")
    url = "https://zh.wikipedia.org/wiki/" + quote((zh or row["zh_name"]).replace(" ", "_"))
    try:
        return {**fetch_html(latin, url, identified=bool(zh and matched_taxon)), "structured": structured}
    except (OSError, ValueError):
        if not structured:
            raise
        return {"source": url, "paragraphs": [], "structured": structured}


def complementary_facts(row, article, args):
    source = article["source"] if article else ""
    output = {field: (*value, source, f"English Wikipedia · {row['latin_name']}")
              for field, value in facts(article["paragraphs"] if article else []).items()}
    if all(output.keys() & set(fields) for fields in GROUPS.values()):
        return output, False
    cache = args.cache / f"{row['species_id']}.zh-botany.json"
    try:
        if cache.is_file():
            chinese = json.loads(cache.read_text(encoding="utf-8"))
        elif args.offline:
            return output, False
        else:
            chinese = chinese_article(row, source)
            write_atomic(cache, json.dumps(chinese, ensure_ascii=False))
    except (OSError, ValueError, KeyError) as exc:
        print(f"{row['species_id']} Chinese fallback: {exc}", flush=True)
        return output, True
    for field, value in chinese_facts(chinese["paragraphs"]).items():
        output.setdefault(field, (*value, chinese["source"], f"中文维基百科 · {row['latin_name']}"))
    for field, value in chinese.get("structured", {}).items():
        output.setdefault(field, value)
    return output, False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--catalog", type=Path, default=CATALOG)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--retry-missing", action="store_true", help="Process only records whose previous run found no fields.")
    parser.add_argument("--delay", type=float, default=0.7)
    args = parser.parse_args()
    if args.offset < 0 or args.limit is not None and args.limit < 1 or args.delay < 0:
        parser.error("Use a nonnegative offset and delay and a positive limit.")
    args.cache.mkdir(parents=True, exist_ok=True)
    initialize(args.db)
    with open_store(args.db) as store:
        rows = seed_taxa(store.db, args.catalog)
        store.db.commit()
        statuses = dict(store.db.execute("SELECT species_id,botany_status FROM taxon_profiles"))
        counts = Counter()
        for row in rows[args.offset:][:args.limit]:
            key, title = row["species_id"], row["latin_name"]
            if (args.retry_missing and statuses[key] != "missing") or (
                    not args.retry_missing and not args.refresh and statuses[key] != "pending"):
                counts["skipped"] += 1
                continue
            try:
                article = collect_one(row, args.cache, offline=args.offline, refresh=args.refresh, delay=args.delay)
            except (OSError, ValueError) as exc:
                print(f"{key} {title}: {exc}", flush=True)
                article = None
            if article is None and args.offline:
                counts["uncached"] += 1
                continue
            data, failed = complementary_facts(row, article, args)
            if not data and (failed or article is None):
                counts["retryable"] += 1
                continue
            with store.db:
                store.db.executemany("""INSERT INTO taxon_traits
                    (species_id,section,field,zh,en,source_url,source_title) VALUES (?,?,?,?,?,?,?)
                    ON CONFLICT(species_id,section,field) DO UPDATE SET zh=excluded.zh,en=excluded.en,
                    source_url=excluded.source_url,source_title=excluded.source_title
                    WHERE taxon_traits.status='automatic'""", [
                    (key, section, field, *data[field])
                    for section, fields in GROUPS.items() for field in fields if field in data])
                groups = store.db.execute("SELECT COUNT(DISTINCT section) FROM taxon_traits WHERE species_id=?",
                                          (key,)).fetchone()[0]
                status = "collected" if groups == 2 else "partial" if groups else "missing"
                store.db.execute("""UPDATE taxon_profiles SET botany_status=?, botany_checked_at=CURRENT_TIMESTAMP
                    WHERE species_id=?""", (status, key))
            counts[status] += 1
            print(f"{key} {title}: {status} ({len(data)} fields)", flush=True)
        print(json.dumps({"registered": len(rows), **counts}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
