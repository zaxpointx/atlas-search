"""Behavior of the combined guide search, using a small local fixture and no network."""
import importlib.util
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('guide_library', ROOT / 'scripts/guide_library.py')
library = importlib.util.module_from_spec(spec)
spec.loader.exec_module(library)
FILL = 'This paragraph explains the topic in enough words to be indexed as a real passage of the guide. ' * 3


class GuideLibraryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / 'repo'
        self.database = self.root / '.cache/guides.sqlite3'
        self.put('library/guides.json', json.dumps({'sources': [
            {'id': 'sheets', 'title': 'Sheets', 'repo': 'x/sheets', 'license': 'MIT', 'topics': ['security']},
            {'id': 'web', 'title': 'Web book', 'urls': ['https://e.test/a'], 'license': 'CC', 'topics': ['software']}]}))
        self.put('library/guides.lock.json', json.dumps({'sheets': {'commit': 'c' * 40},
                 'web': {'pages': {'a.html': {'url': 'https://e.test/a', 'sha256': ''}}}}))
        store = '.cache/src/guides/'
        self.put(store + 'sheets/passwords.md', f'# Password Storage\n\n## Hashing\n\nHash passwords with argon2. {FILL}\n\n'
                                               f'## Salting\n\nSalt every password hash. {FILL}\n')
        self.put(store + 'web/a.html', f'<nav>menu junk</nav><h1 id="top">Retries</h1><p>Back off with jitter. {FILL}</p>')
        lock = json.loads((self.root / 'library/guides.lock.json').read_text())
        for name, record in lock.items():
            self.put(f'{store}{name}/{library.MARK}', json.dumps(library.version(record)))
        self.put('../ornl-public-tech-research/projects/tool.md', '# Tool\n\nChecked 2026-12-01. The tool schedules neutron jobs. '
                 f'[KNOWN: [paper](https://e.test/paper)] {FILL}\n')
        self.put('../national-labs-atlas/index/entries.csv', 'id,date_checked\nproj-x,2026-12-02\n')
        self.put('../national-labs-atlas/projects/x.md', f'# X\n\n`proj-x` balances reactor meshes. {FILL}\n')

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')

    def find(self, query, **options):
        library.build(self.root, self.database)
        db, stale = library.open_db(self.root, self.database)
        self.addCleanup(db.close)
        self.assertEqual(stale, [])
        return library.search(db, query, **options)

    def test_search_spans_guides_and_own_work_with_citations(self):
        hit = self.find('storing a password hash')[0]
        self.assertTrue(hit['url'].startswith(f'https://github.com/x/sheets/blob/{"c" * 40}/passwords.md?plain=1#L'))
        self.assertEqual(self.find('neutron jobs')[0]['atlas'], 'ornl')
        web = self.find('jitter')[0]
        self.assertEqual(web['url'], 'https://e.test/a#top')
        self.assertNotIn('menu junk', web['excerpt'])

    def test_every_result_says_how_far_to_trust_it(self):
        hit = self.find('neutron jobs')[0]
        self.assertEqual((hit['sources'], hit['checked'], hit['evidence']), (['https://e.test/paper'], '2026-12-01', 'KNOWN'))
        entry = self.find('reactor meshes')[0]
        self.assertEqual((entry['checked'], entry['evidence']), ('2026-12-02', 'not labeled'))
        self.assertEqual(self.find('jitter')[0]['evidence'], 'GUIDE')

    def test_atlas_filter(self):
        self.assertEqual({r['atlas'] for r in self.find('passage guide topic', collection='labs')}, {'labs'})

    def test_one_atlas_can_fill_the_whole_list(self):
        for i in range(5):
            self.put(f'../national-labs-atlas/projects/m{i}.md', f'# M{i}\n\nMeshes number {i}. {FILL}\n')
        self.assertGreater(len(self.find('meshes', collection='labs')), 3)

    def test_a_release_date_is_not_a_check_date(self):
        self.put('../ornl-public-tech-research/projects/old.md', f'# Old\n\nThe zebrafish tool was released 2026-11-30. {FILL}\n')
        self.assertEqual(self.find('zebrafish')[0]['checked'], 'not recorded')

    def test_verdict_says_when_nothing_is_close(self):
        row = {'similarity': 0.5, 'weak': False}
        self.assertTrue(library.verdict([]).startswith('NOT COVERED'))
        self.assertTrue(library.verdict([row]).startswith('PROBABLY NOT COVERED'))
        self.assertTrue(library.verdict([row, {'similarity': 0.66, 'weak': False}]).startswith('THIN'))
        self.assertTrue(library.verdict([row, {'similarity': 0.8, 'weak': False}]).startswith('On topic'))
        self.assertTrue(library.verdict([{'similarity': None, 'weak': True}]).startswith('THIN'))
        self.assertTrue(library.verdict([dict(row, asked=0.9)]).startswith('On topic'))

    def test_one_page_fills_one_slot(self):
        ids = [r['id'] for r in self.find('password argon2 salt hash')]
        self.assertEqual(sum('passwords.md' in i for i in ids), 1)

    def test_weak_match_names_the_missing_words(self):
        hit = self.find('password kubernetes')[0]
        self.assertEqual(hit['missing_words'], ['kubernetes'])
        self.assertLess(hit['coverage'], 0.5)

    def test_topic_and_source_filters(self):
        self.assertEqual(self.find('password', topic='software'), [])
        self.assertEqual(self.find('passage guide', source='web')[0]['guide'], 'Web book')

    def test_query_operators_are_treated_as_words(self):
        self.assertTrue(self.find('password" OR heading:* NEAR('))
        with self.assertRaises(ValueError):
            self.find('?!')

    def test_edited_notes_are_reported_as_stale(self):
        self.find('tool')
        self.put('../ornl-public-tech-research/projects/tool.md', '# Tool\n\nchanged')
        db, stale = library.open_db(self.root, self.database)
        db.close()
        self.assertEqual(stale, ['ornl'])

    def test_missing_guides_are_reported(self):
        self.put('library/guides.lock.json', '{}')
        self.assertIn('sheets', library.build(self.root, self.database)['missing'])

    def test_build_refuses_a_foreign_database(self):
        self.database.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.database) as db:
            db.execute('CREATE TABLE mine(x)')
        db.close()
        with self.assertRaisesRegex(ValueError, 'refusing'):
            library.build(self.root, self.database)

    def test_passages_keep_fences_whole_and_line_numbers(self):
        lines = ['# A', '', FILL, '```', '# not a heading', '```', '## B', FILL]
        found = list(library.passages(lines, None))
        self.assertEqual([(x[0], x[1]) for x in found], [('A', 1), ('A > B', 7)])
        self.assertIn('# not a heading', found[0][2])

    def test_failed_fetch_keeps_the_old_copy(self):
        with patch.object(library, 'fetch_git', side_effect=ValueError('offline')):
            result = library.fetch(self.root, ['sheets'])
        self.assertEqual(result['errors'], {'sheets': 'offline'})
        self.assertTrue((self.root / '.cache/src/guides/sheets/passwords.md').is_file())
        self.assertEqual(library.read_json(self.root / 'library/guides.lock.json')['sheets']['commit'], 'c' * 40)

    def test_text_is_never_cited_at_a_version_it_is_not(self):
        lock = json.loads((self.root / 'library/guides.lock.json').read_text())
        lock['sheets']['commit'] = 'd' * 40
        self.put('library/guides.lock.json', json.dumps(lock))
        self.assertIn('sheets', library.build(self.root, self.database)['missing'])
        with patch.object(library, 'fetch_git', return_value={'commit': 'd' * 40, 'files': 0}) as git:
            library.fetch(self.root)
        git.assert_called_once()

    def test_cut_off_download_is_reported_and_others_are_kept(self):
        with patch.object(library, 'fetch_http', side_effect=library.http.client.IncompleteRead(b'')), \
                patch.object(library, 'fetch_git', return_value={'commit': 'd' * 40, 'files': 0}):
            result = library.fetch(self.root, update=True)
        self.assertEqual(list(result['errors']), ['web'])
        self.assertEqual(library.read_json(self.root / 'library/guides.lock.json')['sheets']['commit'], 'd' * 40)

    def test_stray_hidden_files_are_ignored(self):
        self.put('.cache/src/guides/web/.DS_Store', 'junk')
        self.assertTrue(self.find('jitter'))

    def test_inline_fence_siblings_and_long_sections_keep_true_positions(self):
        lines = ['# A', '## One', 'Short.', '## Two', '```x```', '', *([FILL, ''] * 12), '## Three', FILL]
        found = list(library.passages(lines, None))
        self.assertEqual(found[0][0], 'A > One')
        self.assertEqual(found[-1][0], 'A > Three')
        for _, line, body in found:
            self.assertIn(body.split('\n')[0], '\n'.join(lines[line - 1:line + 2]))

    def test_section_ids_and_omitted_text(self):
        page = library.Page('<section id="s1"><h2>Why</h2><p>x</p></section><h2><a id="s2"></a>How</h2>')
        self.assertEqual(page.anchors, {'Why': 's1', 'How': 's2'})
        self.assertEqual(library.clean_line('Use {% data reusables.actions.note %} now'), 'Use [omitted: note] now')

    def fake_ollama(self, path, payload=None, timeout=0):
        """Meaning stand-in: texts about losing work and jitter point the same way."""
        if path == 'tags':
            return {'models': [{'name': library.MODEL, 'digest': self.digest}]}
        self.embedded += len(payload['input'])
        return {'embeddings': [[1.0 if ('jitter' in x or 'overload' in x) == (i % 2 == 0) else -1.0 for i in range(16)]
                               for x in payload['input']]}

    def test_meaning_finds_what_words_miss_and_reuses_vectors(self):
        self.digest, self.embedded = 'one', 0
        with patch.object(library, 'ollama', self.fake_ollama):
            total = library.build(self.root, self.database)['passages']
            self.assertEqual(library.embed_missing(self.database), total)
            self.assertEqual(library.embed_missing(self.database), 0)
            db, _ = library.open_db(self.root, self.database)
            self.addCleanup(db.close)
            options = dict(mode='both', database=self.database)
            self.assertEqual(library.search(db, 'overload', **options)[0]['guide'], 'Web book')
            self.assertEqual(library.search(db, 'overload'), [])
            self.assertEqual({r['atlas'] for r in library.search(db, 'overload', collection='ornl', **options)}, {'ornl'})
            self.put('../ornl-public-tech-research/projects/tool.md', f'# Tool\n\nRewritten. {FILL}\n')
            library.build(self.root, self.database)
            self.assertEqual(library.embed_missing(self.database), 1)
            self.digest = 'two'
            self.assertEqual(library.embed_missing(self.database), total)

    def test_an_everyday_question_leads_to_its_section(self):
        self.digest, self.embedded = 'one', 0
        self.put('library/asks/sheets.json', json.dumps({'sheets:passwords.md': {'Salting': ['server overload'], 'Gone': ['x']}}))
        with patch.object(library, 'ollama', self.fake_ollama):
            built = library.build(self.root, self.database)
            self.assertEqual((built['asks'], built['asks_without_a_section']), (1, 1))
            library.embed_missing(self.database)
            db, _ = library.open_db(self.root, self.database)
            self.addCleanup(db.close)
            hit = library.search(db, 'overload', source='sheets', mode='both', database=self.database)[0]
            self.assertTrue(hit['heading'].endswith('Salting'))
            self.assertGreater(hit['asked'], 0)

    def test_checking_notes_are_not_answers_but_lend_their_links(self):
        self.put('../ornl-public-tech-research/projects/two.md', f'# Two\n\n## How\n\nIt sorts walrus calls. {FILL}\n\n'
                 f'## Sources\n\nhttps://e.test/walrus {FILL}\n')
        hits = [r for r in self.find('walrus') if 'two.md' in r['id']]
        self.assertEqual([(r['heading'], r['sources'], r['sources_for']) for r in hits],
                         [('Two > How', ['https://e.test/walrus'], 'page')])

    def test_good_and_bad_examples_stay_together(self):
        lines = ['# A', '## Rename', '### Bad', FILL, '### Good', FILL, '## Next', FILL]
        found = list(library.passages(lines, None))
        self.assertEqual([x[0] for x in found], ['A > Rename', 'A > Next'])
        self.assertIn('Good', found[0][2])

    def test_other_sections_of_a_page_are_listed_under_its_best_one(self):
        hit = self.find('password argon2 salt hash')[0]
        self.assertEqual({hit['heading'].split(' > ')[-1], hit['more'][0]['heading']}, {'Hashing', 'Salting'})

    def test_search_falls_back_to_words_without_ollama(self):
        library.build(self.root, self.database)
        db, _ = library.open_db(self.root, self.database)
        self.addCleanup(db.close)
        library.vector_path(self.database).touch()
        with patch.object(library, 'ollama', side_effect=library.NoModel('off')), patch('sys.stderr'):
            self.assertTrue(library.search(db, 'jitter', mode='both', database=self.database))
            with self.assertRaises(ValueError):
                library.search(db, 'jitter', mode='meaning', database=self.database)

    def test_interrupted_embedding_resumes(self):
        self.digest, self.embedded, calls = 'one', 0, []

        def flaky(path, payload=None, timeout=0):
            if path == 'embed':
                calls.append(1)
                if len(calls) > 1:
                    raise library.NoModel('stopped')
            return self.fake_ollama(path, payload)
        total = library.build(self.root, self.database)['passages']
        with patch.object(library, 'ollama', flaky), self.assertRaises(library.NoModel):
            library.embed_missing(self.database, batch=1)
        with patch.object(library, 'ollama', self.fake_ollama):
            self.assertEqual(library.embed_missing(self.database, batch=1), total - 1)

    def test_glob_star_stays_in_one_folder(self):
        self.assertTrue(library.matches('a/b/c.md', ['a/**/*.md']))
        self.assertTrue(library.matches('a/c.md', ['a/**/*.md']))
        self.assertFalse(library.matches('a/b/c.md', ['a/*.md']))
        self.assertTrue(library.matches('x/guide.fr.md', ['**/*.??.md']))


if __name__ == '__main__':
    unittest.main()
