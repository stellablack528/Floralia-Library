"""Exercise the offline, portable CLI and the standalone release boundary."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / 'skills/floralia-botany'
CLI = SKILL / 'scripts/query.py'
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'src')]
from build_floralia_skill import atlas_data, folio_data, package
from check_skill_release_scope import AGENSI_ALLOWED, ALLOWED
from culture_scope import REGIONS, outside_scope


# In addition to using -S, fail the subprocess if it attempts any socket, URL,
# database, or ML access. Run the actual executable through Python's runpy.
OFFLINE = '''
import runpy, sys
def block(event, args):
    if event.startswith(('socket.', 'urllib.Request', 'sqlite3.')):
        raise AssertionError('Offline boundary crossed: ' + event)
    if event == 'import' and args[0].split('.')[0] in {'sqlite3', 'torch', 'torchvision', 'open_clip'}:
        raise AssertionError('Unexpected dependency: ' + args[0])
sys.addaudithook(block)
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name='__main__')
'''


def invoke(*args, cli=CLI, cwd=ROOT, offline=False):
    python = [sys.executable, '-I', '-S']
    if offline:
        python += ['-c', OFFLINE]
    return subprocess.run([*python, str(cli), *args], cwd=cwd, capture_output=True,
                          text=True, encoding='utf-8', timeout=20)


class FloraliaSkillTests(unittest.TestCase):
    def query(self, *args, **options):
        process = invoke(*args, '--json', **options)
        self.assertEqual(process.stderr, '')
        return process.returncode, json.loads(process.stdout)

    def test_exact_multilingual_casefold_and_bilingual_output(self):
        for text, field in [('荷花', 'zh'), ('SACRED LOTUS', 'en'), ('ｎｅｌｕｍｂｏ　ｎｕｃｉｆｅｒａ', 'latin')]:
            with self.subTest(query=text):
                code, data = self.query(text, '--field', field, '--match', 'exact')
                self.assertEqual(code, 0)
                plant = data['results'][0]
                self.assertEqual(plant['latin_name'], 'Nelumbo nucifera')
                self.assertEqual(plant['match']['kind'], 'exact')
                self.assertEqual(set(plant['names']), {'zh', 'en'})
        code, single = self.query('荷花', '--lang', 'en', '--limit', '1')
        self.assertEqual(code, 0)
        self.assertEqual(set(single['results'][0]['names']), {'en'})
        self.assertTrue(single['results'][0]['folio']['culture'])

    def test_fuzzy_typo_and_exact_family_genus_ordering(self):
        code, data = self.query('Prunus persca', '--field', 'latin', '--limit', '3')
        self.assertEqual(code, 0)
        self.assertEqual(data['results'][0]['latin_name'], 'Prunus persica')
        self.assertEqual(data['results'][0]['match']['kind'], 'fuzzy')
        for text, field in [('Prunus', 'genus'), ('蔷薇科', 'family')]:
            code, many = self.query(text, '--field', field, '--match', 'exact', '--limit', '3')
            self.assertEqual(code, 0)
            self.assertGreater(many['total'], 3)
            self.assertEqual(len(many['results']), 3)
            actual = [row['latin_name'].casefold() for row in many['results']]
            self.assertEqual(actual, sorted(actual))
            self.assertTrue(all(r['match']['field'] == field for r in many['results']))
        code, candidates = self.query('rose', '--limit', '7')
        self.assertEqual(code, 0)
        tiers = {'exact': 0, 'prefix': 1, 'substring': 2, 'fuzzy': 3}
        actual = [tiers[row['match']['kind']] for row in candidates['results']]
        self.assertEqual(actual, sorted(actual))

    def test_empty_unknown_long_special_and_argument_errors(self):
        code, result = self.query('xyzzy-85872908-impossible')
        self.assertEqual((code, result['error']['code'], result['results']), (1, 'no_match', []))
        for args in [('',), ('玫' * 161,), ('※!$💐',), ('梅\n花',), ('\u200b梅',),
                     ('梅花', '--limit', '0'), ('梅花', '--lang', 'es'), ()]:
            with self.subTest(args=args):
                code, error = self.query(*args)
                self.assertEqual((code, error['error']['code']), (2, 'invalid_input'))
        code, special = self.query('Paeonia × suffruticosa', '--field', 'latin', '--match', 'exact')
        self.assertEqual(code, 0)
        self.assertEqual(special['results'][0]['latin_name'], 'Paeonia × suffruticosa')

    def test_published_snapshot_keeps_empty_profiles_and_vetted_culture(self):
        folios = folio_data(ROOT)
        plants = atlas_data(ROOT, folios)
        for name, expected in [('plants', plants), ('folios', folios)]:
            bundle = json.loads((SKILL / 'references' / f'{name}.json').read_bytes())
            self.assertEqual(bundle[name], expected)
        self.assertEqual((len(plants), len(folios)), (1000, 42))
        self.assertEqual(Counter(row['botany_status'] for row in plants),
                         {'collected': 624, 'partial': 267, 'missing': 109})
        for row in plants:
            if row['botany_status'] == 'missing':
                self.assertEqual(row['biological_traits'], [])
                self.assertEqual(row['morphology'], [])
            for record in row['literature']:
                self.assertIn(record['culture_region'], REGIONS)
                self.assertNotIn('excerpt', record)
        for folio in folios:
            for record in folio['culture']:
                self.assertIn(record['culture_region'], REGIONS)
                self.assertFalse(outside_scope(*record['summary'].values(), *record['theme'].values()))
                self.assertNotIn('excerpt', record)
            self.assertIn(folio['flower_language']['culture_region'], REGIONS)
            self.assertFalse(outside_scope(*folio['flower_language']['text'].values()))
        self.assertEqual(sum(len(plant['literature']) for plant in plants), 2)

    def test_isolated_zip_unicode_path_cross_directory_and_offline(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            archive_path, unpacked = root / '独立资料.zip', root / '中文 资料包'
            package(archive_path)
            with ZipFile(archive_path) as archive:
                self.assertEqual(set(archive.namelist()), ALLOWED)
                self.assertIsNone(archive.testzip())
                archive.extractall(unpacked)
            self.assertLess(archive_path.stat().st_size, 5_000_000)
            elsewhere = root / '其他 工作目录'
            elsewhere.mkdir()
            cli = unpacked / 'scripts/query.py'
            code, data = self.query('梅花', '--lang', 'zh', '--match', 'exact', cli=cli, cwd=elsewhere, offline=True)
            self.assertEqual(code, 0)
            self.assertEqual(data['results'][0]['id'], 'folio:plum-blossom')
            self.assertEqual(set(data['results'][0]['names']), {'zh'})
            display = invoke('梅花', '--lang', 'zh', '--limit', '1', cli=cli, cwd=elsewhere, offline=True)
            self.assertEqual(display.returncode, 0)
            self.assertIn('梅花', display.stdout)
            self.assertEqual(display.stderr, '')
            (unpacked / 'references/folios.json').unlink()
            code, missing = self.query('梅花', cli=cli, cwd=elsewhere, offline=True)
            self.assertEqual((code, missing['error']['code']), (3, 'data_error'))

    def test_agensi_script_runs_alone_without_a_network_or_sibling_files(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            archive_path = root / 'agensi.zip'
            package(archive_path, agensi=True)
            script_dir = root / '执行目录'
            script_dir.mkdir()
            cli = script_dir / 'query.py'
            with ZipFile(archive_path) as archive:
                self.assertEqual(set(archive.namelist()), AGENSI_ALLOWED)
                self.assertIsNone(archive.testzip())
                cli.write_bytes(archive.read('scripts/query.py'))
            elsewhere = root / '其他目录'
            elsewhere.mkdir()
            for args in [('梅花', '--lang', 'zh', '--match', 'exact'),
                         ('SACRED LOTUS', '--field', 'en', '--match', 'exact'),
                         ('Prunus persca', '--field', 'latin', '--limit', '3'),
                         ('xyzzy-85872908-impossible',)]:
                with self.subTest(args=args):
                    expected = self.query(*args, offline=True)
                    actual = self.query(*args, cli=cli, cwd=elsewhere, offline=True)
                    self.assertEqual(actual, expected)


if __name__ == '__main__':
    unittest.main()
