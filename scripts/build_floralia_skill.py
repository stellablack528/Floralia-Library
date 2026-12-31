"""Project the published Floralia data and package a standalone offline skill."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from check_skill_release_scope import AGENSI_ALLOWED, ALLOWED, check_zip

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / 'skills/floralia-botany'
sys.path.insert(0, str(ROOT / 'src'))
from culture_scope import REGIONS, outside_scope


FLOWER_LANGUAGE_REGIONS = {
    'Kate Greenaway · Language of Flowers (1884)': 'western',
    'The Language of Flowers: Including Floral Poetry (1884)': 'western',
    'The Poetry of Flowers (1859), p. 42 · cited by J. Stewart': 'western',
    'Jane Loudon · British Wild Flowers': 'western',
    'Spring catalogue, 1903': 'western',
    'The Botanical Magazine, Vol. VII': 'western',
    'Purple Splendor': 'western',
    '周敦颐《爱莲说》 · On the Love of the Lotus': 'chinese',
    '中国十大传统名花 · Ten Traditional Chinese Flowers': 'chinese',
    '桂花的文化内涵 · The cultural meaning of sweet osmanthus': 'chinese',
    '紫薇花': 'chinese',
    '本草纲目·石蒜': 'chinese',
}


def take(row, fields):
    return {field: row[field] for field in fields if field in row}


def locale(zh, en):
    return {'zh': zh, 'en': en}


def culture(row, *texts):
    if row.get('culture_region') not in REGIONS or outside_scope(*texts):
        raise ValueError(f'Unapproved cultural scope in {row.get("title", "entry")}')
    return row


def panels(data):
    return {section: [take(row, ('field', 'zh', 'en', 'source_url', 'source_title', 'status'))
                      for row in data[section]] for section in ('biological_traits', 'morphology')}


def folio_data(root):
    # js/data.js publishes a JSON array in a JS assignment. Decode the array without executing JS.
    source = (root / 'js/data.js').read_text(encoding='utf-8-sig')
    folios, _ = json.JSONDecoder().raw_decode(source.split('FF.data = { flowers: ', 1)[1].lstrip())
    records = []
    for row in folios:
        english = row['english']
        notes = []
        for item, translated in zip(row['culture'], english['culture'], strict=True):
            kind, title, summary = translated[:3]
            note = take(item, ('culture_region', 'creator', 'title', 'publisher', 'url', 'locator'))
            note.update(kind=locale(item['kind'], kind), theme=locale(item['theme'], title),
                        summary=locale(item['our_summary'], summary))
            if len(translated) == 5:
                note.update(title_en=translated[3], creator_en=translated[4])
            elif len(translated) != 3:
                raise ValueError(f'Unexpected culture translation structure: {row["key"]}')
            notes.append(culture(note, item['kind'], item['theme'], item['creator'], item['title'],
                                 item['our_summary'], item['locator'], *translated))
        language = row['flower_language']
        citation = take(language['source'], ('title', 'publisher', 'url'))
        region = FLOWER_LANGUAGE_REGIONS[citation['title']]
        meaning = culture({'culture_region': region, 'text': locale(language['zh'], language['en']),
                           'locator': language['locator'], 'source': citation}, language['zh'], language['en'],
                          language['locator'], citation['title'])
        records.append({'key': row['key'], 'zh_name': row['zh'], 'en_name': row['en'], 'latin_name': row['latin'],
                        'family': english['family'], 'family_zh': row['family'], 'genus_zh': row['genus'],
                        'genus': row['latin'].split()[0], 'culture': notes, 'flower_language': meaning, **panels(row)})
    if len({row['key'] for row in records}) != len(records) or len(records) != 42:
        raise ValueError('Expected 42 unique published folios')
    return records


def atlas_data(root, folios):
    directory = root / 'js/taxa'
    manifest = json.loads((directory / 'index.json').read_bytes())
    index, buckets = manifest['index'], manifest['buckets']
    if manifest['schema'] != 1 or len(index) != 1000 or len(buckets) != 32:
        raise ValueError('Unexpected published atlas schema or size')
    details = {}
    for i, name in enumerate(buckets):
        match = re.fullmatch(r'detail-(\d{2})-([a-f0-9]{16})\.json', name)
        if not match or int(match[1]) != i:
            raise ValueError(f'Invalid shard name: {name}')
        raw = (directory / name).read_bytes()
        if sha256(raw).hexdigest()[:16] != match[2]:
            raise ValueError(f'Shard hash mismatch: {name}')
        for key, detail in json.loads(raw).items():
            taxon = re.fullmatch(r'inat-([1-9][0-9]*)', key)
            if not taxon or int(taxon[1]) % 32 != i or key in details:
                raise ValueError(f'Duplicate or misplaced taxon: {key}')
            details[key] = detail
    ids = {row['species_id'] for row in index}
    if len(ids) != 1000 or ids != details.keys():
        raise ValueError('Atlas index and published detail records disagree')
    folio_by_key = {row['key']: row for row in folios}
    result = []
    for row in index:
        detail = details[row['species_id']]
        plant = {**take(row, ('species_id', 'zh_name', 'en_name', 'latin_name', 'family', 'genus',
                              'page_slug', 'botany_status')), 'source': detail['source'], **panels(detail)}
        literary = []
        for entry in detail['literary_records']:
            if entry.get('review_status') != 'approved':
                continue
            note = take(entry, ('title', 'author', 'url', 'locator', 'language', 'culture_region'))
            literary.append(culture(note, entry['title'], entry['author'], entry['locator']))
        plant['literature'] = literary
        if row.get('page_slug'):
            if folio_by_key[row['page_slug']]['latin_name'] != row['latin_name']:
                raise ValueError(f'Linked folio taxonomy differs: {row["species_id"]}')
        context = detail.get('literary_context')
        if context:
            keys = [item['folio_key'] for item in context['origins']]
            if context['relation'] not in ('genus', 'family') or not all(k in folio_by_key for k in keys):
                raise ValueError(f'Invalid related folio: {row["species_id"]}')
            plant['related_folios'] = {'relation': context['relation'], 'keys': keys}
        result.append(plant)
    return result


def write_snapshot(root=ROOT, skill=SKILL):
    folios = folio_data(root)
    plants = atlas_data(root, folios)
    reference = skill / 'references'
    reference.mkdir(parents=True, exist_ok=True)
    for name, records in [('plants', plants), ('folios', folios)]:
        path = reference / f'{name}.json'
        content = json.dumps({'schema': 1, name: records}, ensure_ascii=False, separators=(',', ':')) + '\n'
        path.write_bytes(content.encode('utf-8'))


def agensi_files(skill):
    templates = ROOT / 'scripts/agensi-floralia'
    files = {name: (skill / name).read_bytes() for name in AGENSI_ALLOWED}
    for name in ('SKILL.md', 'README.md'):
        files[name] = (templates / name).read_bytes()
    script = files['scripts/query.py'].decode('utf-8')
    marker = 'EMBEDDED_DATA = None'
    if script.count(marker) != 1 or len(script.encode('utf-8')) >= 20_000:
        raise ValueError('Unexpected standalone script layout or logic size')
    data = ['EMBEDDED_DATA = {']
    for name in ('plants', 'folios'):
        reference = json.loads((skill / 'references' / f'{name}.json').read_bytes())
        # Readable UTF-8 literals. One record per line so it can be reviewed and copied intact.
        content = json.dumps(reference, ensure_ascii=False, indent=None, separators=(',', ':'))
        entries = [json.dumps(row, ensure_ascii=False, separators=(',', ':')) for row in reference[name]]
        head = f'{{"schema":{reference["schema"]},"{name}":['
        lines = [head, *[line + ',' for line in entries[:-1]], entries[-1], ']}']
        if ''.join(lines) != content:
            raise ValueError('Embedded data projection differs from standalone references')
        data.append(f'    {name!r}: (')
        data.extend(f'        {line!r}' for line in lines)
        data.append('    ),')
    data.append('}')
    rendered = script.replace(marker, '\n'.join(data), 1)
    compile(rendered, 'query.py', 'exec')
    files['scripts/query.py'] = rendered.encode('utf-8')
    return files


def package(output, skill=SKILL, *, agensi=False):
    # Use a fixed member set and ZIP timestamps, independently of the checkout's other contents.
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=output.parent, suffix='.tmp', delete=False) as stream:
        temporary = Path(stream.name)
    try:
        files = agensi_files(skill) if agensi else {name: (skill / name).read_bytes() for name in ALLOWED}
        with ZipFile(temporary, 'w', compression=ZIP_DEFLATED, compresslevel=9) as archive:
            for name, raw in sorted(files.items()):
                if re.search(rb'(?:(?<![\w])[A-Za-z]:[\\/]|file://|/(?:home|Users|workspace|mnt/data)/)', raw):
                    raise ValueError(f'Absolute local path in {name}')
                member = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                archive.writestr(member, raw, compress_type=ZIP_DEFLATED, compresslevel=9)
        check_zip(temporary, agensi=agensi)
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--agensi', action='store_true', help='embed the references for per-file script execution')
    args = parser.parse_args()
    write_snapshot()
    filename = 'floralia-botany-agensi.zip' if args.agensi else 'floralia-botany.zip'
    output = args.output or ROOT / 'dist' / filename
    package(output, agensi=args.agensi)
    print(f'{output} | {output.stat().st_size:,} bytes | SHA-256 {sha256(output.read_bytes()).hexdigest()}')


if __name__ == '__main__':
    main()
