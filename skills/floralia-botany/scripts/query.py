"""Search the bundled Floralia atlas and curated folios offline with Python 3.10+."""
import argparse
from difflib import SequenceMatcher
import json
from pathlib import Path
import re
import sys
import unicodedata


REFERENCE = Path(__file__).resolve().parents[1] / 'references'
EMBEDDED_DATA = None
FIELDS = ('zh', 'en', 'latin', 'family', 'genus')
REGIONS = {'chinese', 'western'}
MAX_QUERY = 160


class QueryError(ValueError):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise QueryError(message)


def normalized(value):
    text = unicodedata.normalize('NFKC', value).casefold().replace('×', ' x ')
    text = ''.join(char for char in unicodedata.normalize('NFKD', text) if not unicodedata.combining(char))
    return ' '.join(re.sub(r'[^\w]+|_', ' ', text).split())


def valid_query(value):
    if len(value) > MAX_QUERY:
        raise QueryError(f'Query must be at most {MAX_QUERY} characters.')
    if any(unicodedata.category(char).startswith('C') for char in value):
        raise QueryError('Control and invisible formatting characters are not supported.')
    key = normalized(value)
    if not key:
        raise QueryError('Enter a plant name, scientific name, family, or genus.')
    return key


def load_records(directory, name):
    if EMBEDDED_DATA is None:
        with (directory / f'{name}.json').open(encoding='utf-8') as stream:
            data = json.load(stream)
    else:
        data = json.loads(EMBEDDED_DATA[name])
    if data['schema'] != 1 or not isinstance(data[name], list):
        raise ValueError('Unsupported bundled data schema')
    return data[name]


def catalog(directory=REFERENCE):
    plants = load_records(directory, 'plants')
    folios = load_records(directory, 'folios')
    by_folio = {row['key']: row for row in folios}
    if len(by_folio) != len(folios):
        raise ValueError('Duplicate folio key')
    for folio in folios:
        for entry in [*folio['culture'], folio['flower_language']]:
            if entry['culture_region'] not in REGIONS:
                raise ValueError('Unsupported cultural region in bundled folio')
    families, genera = {}, {}
    for folio in folios:
        families.setdefault(folio['family'].casefold(), set()).add(folio['family_zh'])
        genera.setdefault(folio['genus'].casefold(), set()).add(folio['genus_zh'])
    linked = set()
    rows = []
    for plant in plants:
        if any(item['culture_region'] not in REGIONS for item in plant['literature']):
            raise ValueError('Unsupported cultural region in bundled literature')
        folio = by_folio[plant['page_slug']] if plant.get('page_slug') else None
        if folio:
            linked.add(folio['key'])
        rows.append((plant['species_id'], plant, folio))
    rows.extend((f'folio:{folio["key"]}', None, folio) for folio in folios if folio['key'] not in linked)
    return rows, by_folio, families, genera


def matches(query, values, exact_only):
    best = None
    for index, field in enumerate(FIELDS):
        for value in values.get(field, []):
            candidate = normalized(value)
            if not candidate:
                continue
            if candidate == query:
                tier, kind, similarity = 0, 'exact', 1.
            elif exact_only:
                continue
            elif candidate.startswith(query):
                tier, kind, similarity = 1, 'prefix', len(query) / len(candidate)
            elif query in candidate:
                tier, kind, similarity = 2, 'substring', len(query) / len(candidate)
            elif len(query) >= 3:
                similarity = SequenceMatcher(None, query, candidate, autojunk=False).ratio()
                if similarity < (.66 if len(query) <= 4 else .72):
                    continue
                tier, kind = 3, 'fuzzy'
            else:
                continue
            quality = (tier, -similarity, index)
            if best is None or quality < best[0]:
                best = (quality, {'field': field, 'kind': kind, 'score': round(similarity, 4)})
    return best


def rank(query, records, families, genera, field, exact_only):
    results = []
    for key, plant, folio in records:
        primary = plant or folio
        names = {name: [primary[f'{name}_name']] for name in ('zh', 'en', 'latin')}
        if plant and folio:
            for name in ('zh', 'en'):
                names[name].append(folio[f'{name}_name'])
        names['family'] = [primary['family'], *sorted(families.get(primary['family'].casefold(), ()))]
        names['genus'] = [primary['genus'], *sorted(genera.get(primary['genus'].casefold(), ()))]
        if field != 'any':
            names = {field: names[field]}
        match = matches(query, names, exact_only)
        if match:
            quality, evidence = match
            results.append((quality, normalized(primary['latin_name']), key, plant, folio, evidence))
    return sorted(results, key=lambda item: item[:3])


def translation(values, lang):
    return {code: values[code] for code in ('zh', 'en') if lang in (code, 'both')}


def project_panels(row, lang):
    return {section: [{**{key: value for key, value in trait.items() if key not in ('zh', 'en')},
                       'text': translation(trait, lang)} for trait in row[section]]
            for section in ('biological_traits', 'morphology')}


def project_folio(row, lang):
    culture = []
    for card in row['culture']:
        culture.append({key: translation(value, lang) if key in ('kind', 'theme', 'summary') else value
                        for key, value in card.items()})
    flower_language = {**row['flower_language'], 'text': translation(row['flower_language']['text'], lang)}
    return {'key': row['key'], 'culture': culture, 'flower_language': flower_language}


def result_row(match, folios, lang):
    _, _, key, plant, folio, evidence = match
    primary = plant or folio
    result = {'id': key, 'kind': 'atlas' if plant else 'folio', 'match': evidence,
              'names': translation({'zh': primary['zh_name'], 'en': primary['en_name']}, lang),
              'latin_name': primary['latin_name'], 'family': primary['family'], 'genus': primary['genus'],
              'botany_status': plant['botany_status'] if plant else 'curated', **project_panels(primary, lang)}
    if plant:
        result.update(source=plant['source'], literature=plant['literature'])
        if context := plant.get('related_folios'):
            result['related_folios'] = {'relation': context['relation'], 'entries': [
                {'key': name, 'latin_name': folios[name]['latin_name'], 'names': translation(
                    {'zh': folios[name]['zh_name'], 'en': folios[name]['en_name']}, lang)} for name in context['keys']]}
    if folio:
        result['folio'] = project_folio(folio, lang)
    return result


def arguments(argv):
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument('query', help='Chinese, English, scientific name, family, or genus')
    parser.add_argument('--lang', choices=('zh', 'en', 'both'), default='both')
    parser.add_argument('--limit', type=int, default=10, help='return 1 to 100 matches')
    parser.add_argument('--json', action='store_true', help='emit one UTF-8 JSON object')
    parser.add_argument('--field', choices=('any', *FIELDS), default='any')
    parser.add_argument('--match', choices=('exact', 'fuzzy'), default='fuzzy')
    args = parser.parse_args(argv)
    if not 1 <= args.limit <= 100:
        raise QueryError('--limit must be an integer from 1 to 100.')
    return args


def print_error(code, message, as_json, query=None):
    if as_json:
        result = {'ok': False, 'error': {'code': code, 'message': message}}
        if query is not None:
            result.update(query=query, total=0, results=[])
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(message, file=sys.stderr)


def joined(translations):
    return ' / '.join(value for value in translations.values() if value)


def show(results, total, lang):
    zh = lang != 'en'
    print(f'显示 {len(results)} / 共 {total} 项' if zh else f'Showing {len(results)} of {total} matches')
    for number, row in enumerate(results, 1):
        print(f'\n{number}. {joined(row["names"])} — {row["latin_name"]}')
        print(f'   {row["family"]} / {row["genus"]} · {row["match"]["kind"]}')
        for section in ('biological_traits', 'morphology'):
            for trait in row[section]:
                print(f'   {trait["field"]}: {joined(trait["text"])}')
        if row['botany_status'] == 'missing':
            print('   暂无已发布植物描述。' if zh else '   Botanical description pending.')
        if folio := row.get('folio'):
            for record in folio['culture']:
                print(f'   [{record["culture_region"]}] {joined(record["theme"])} — {joined(record["summary"])}')
                print(f'   {record["title"]} · {record["url"]}')
            meaning = folio['flower_language']
            print(f'   {"花语" if zh else "Flower language"}: {joined(meaning["text"])} · {meaning["source"]["title"]}')
        for record in row.get('literature', []):
            print(f'   [{record["culture_region"]}] {record["title"]} · {record["url"]}')
        if related := row.get('related_folios'):
            print(f'   {"同科属延伸" if zh else "Related folios"} ({related["relation"]}): ' +
                  ', '.join(joined(item['names']) for item in related['entries']))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    options = argv[:argv.index('--')] if '--' in argv else argv
    as_json = '--json' in options
    try:
        args = arguments(argv)
        query = valid_query(args.query)
    except QueryError as error:
        print_error('invalid_input', str(error), as_json)
        return 2
    try:
        entries, folios, families, genera = catalog()
        matches_found = rank(query, entries, families, genera, args.field, args.match == 'exact')
        results = [result_row(match, folios, args.lang) for match in matches_found[:args.limit]]
    except (OSError, ValueError, TypeError, KeyError):
        print_error('data_error', 'The bundled Floralia references are missing or invalid.', args.json)
        return 3
    if not results:
        print_error('no_match', 'No matching published plant.', args.json, args.query)
        return 1
    if args.json:
        print(json.dumps({'ok': True, 'query': args.query, 'total': len(matches_found), 'results': results}, ensure_ascii=False))
    else:
        show(results, len(matches_found), args.lang)
    return 0


if __name__ == '__main__':
    # Keep pipes and redirected output UTF-8, including legacy Windows consoles.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    raise SystemExit(main())
