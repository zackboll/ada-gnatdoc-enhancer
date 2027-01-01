"""Fail-closed v0.1.11 comparison contracts, without compilers, release downloads or authorities."""
import hashlib
import importlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1]/'scripts'), *sys.path]):
    audit = importlib.import_module('compare_release_0110_0111')
    authorities = importlib.import_module('release_0111_authorities')
    historical = importlib.import_module('release_0110_authorities')
    qualifier = importlib.import_module('qualify_release_0110_0111')
    historical_runner = importlib.import_module('qualify_historical_0110')
    nested = importlib.import_module('qualify_nested_legacy')
    development = importlib.import_module('check_release_0111_successor')
    next_development = importlib.import_module('check_release_0112_successor')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2)+'\n'


PAGE = 'api/' + 'a'*64 + '.html'
SOURCE = 'api/source/src/demo.ads.html'
DECLARATION = ('<h4 id="%s">Put</h4><pre class=ada-code-snippet><code>procedure Put</code></pre>' % ('b'*64))
ADDED = ('<h4 id="%s">Get</h4><pre class=ada-code-snippet><code>function Get return T</code></pre>' % ('c'*64))


class Publications(unittest.TestCase):
    """Synthetic publications with the structure of real ones; hashes always describe the bytes."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.old, self.new = self.root/'old', self.root/'new'

    def write(self, root, version, schema, *, added=False, link=True):
        # Both engines enhance the same pristine GNATdoc page: its native sections never differ.
        # ``added`` models a declaration that only the candidate inventories (its link, search and source rows).
        files = {PAGE: '<h1>Demo</h1>' + DECLARATION + ADDED,
                 'api/gnatdoc.css': '/* native */', 'api/index.html': '<h1>index</h1>',
                 'api/gnatdoc-search-index.json': json.dumps({'records': [
                     {'name': 'Demo.Put', 'kind': 'operation', 'href': PAGE[4:]+'#'+'b'*64},
                     *([{'name': 'Demo.Get', 'kind': 'operation', 'href': PAGE[4:]+'#'+'c'*64}] if added else [])]})}
        view = None
        if schema:
            files[SOURCE] = '<p><samp>demo.ads</samp></p><pre class="source-code"><a id="L1">package Demo is</a></pre>'
            if link:
                files[PAGE] = files[PAGE].replace('</h4>', '</h4> <a class="view-source" href="source/src/demo.ads.html#L2">'
                                                  'View specification</a>', 1)
            if added:
                files[PAGE] = files[PAGE].replace('>Get</h4>', '>Get</h4> <a class="view-source" '
                                                  'href="source/src/demo.ads.html#L3">View specification</a>', 1)
            declarations = [dict(kind='package', name='Demo', line=1, anchor=None),
                            dict(kind='procedure', name='Demo.Put', line=2, anchor='b'*64, body_omission='none')]
            if added:
                declarations.append(dict(kind='function', name='Demo.Get', line=3, anchor='c'*64, body_omission='none'))
            view = dict(schema_version=schema, files=[dict(package='Demo', source='src/demo.ads', page=SOURCE,
                                                           declarations=declarations)], bodies=[])
        for name, text in files.items():
            (root/name).parent.mkdir(parents=True, exist_ok=True)
            (root/name).write_text(text)
        data = dict(enhancer_version=version, project='Demo', counts=dict(links=1 + added),
                    output_sha256={n: sha((root/n).read_bytes()) for n in files})
        if view is not None:
            data['source_view'] = view
        (root/audit.MANIFEST).write_text(canonical(data))

    def pair(self, schema, **options):
        self.write(self.old, '0.1.10', schema)
        self.write(self.new, '0.1.11', schema, **options)

    def reseal(self, root):
        path = root/audit.MANIFEST
        data = json.loads(path.read_bytes())
        data['output_sha256'] = {n: sha((root/n).read_bytes()) for n in data['output_sha256']}
        path.write_text(canonical(data))


class ExactVersionParity(Publications):
    def test_version_only_in_every_mode_for_both_authorities(self):
        for schema in (0, 1, 2):
            for authority in ('official', 'frozen'):
                with self.subTest(schema=schema, authority=authority):
                    shutil.rmtree(self.old, ignore_errors=True); shutil.rmtree(self.new, ignore_errors=True)
                    self.pair(schema)
                    report = audit.compare(self.old, self.new, authority=authority, schema=schema)
                    self.assertEqual(report['changed_files'], [audit.MANIFEST])

    def test_candidate_output_is_never_its_own_authority(self):
        # A v0.1.11 candidate compared with itself has no v0.1.10 baseline.
        self.pair(0)
        with self.assertRaisesRegex(ValueError, 'unexpected baseline/candidate version'):
            audit.compare(self.new, self.new, authority='frozen', schema=0)
        # A v0.1.10 output cannot pass as the candidate either.
        with self.assertRaisesRegex(ValueError, 'unexpected baseline/candidate version'):
            audit.compare(self.old, self.old, authority='frozen', schema=0)

    def test_wrong_previous_and_noncanonical_versions_rejected(self):
        for marker in (audit.OLD, b'  "enhancer_version": "0.1.9",\n', b'  "enhancer_version": "0.1.12",\n',
                       audit.NEW.replace(b': ', b':'), audit.NEW*2):
            with self.subTest(marker=marker):
                self.pair(0)
                path = self.new/audit.MANIFEST
                path.write_bytes(path.read_bytes().replace(audit.NEW, marker))
                with self.assertRaises(ValueError):
                    audit.compare(self.old, self.new, authority='official', schema=0)

    def test_baseline_must_be_exactly_canonical_v0110(self):
        for label, change in (('v0.1.9', lambda raw: raw.replace(b'"0.1.10"', b'"0.1.9"')),
                              ('v0.1.11', lambda raw: raw.replace(b'"0.1.10"', b'"0.1.11"')),
                              ('noncanonical', lambda raw: raw.replace(b'": ', b'":', 1)),
                              ('noncanonical', lambda raw: raw.replace(b'": ', b'":', 1))):
            with self.subTest(label):
                self.pair(0)
                path = self.old/audit.MANIFEST
                path.write_bytes(change(path.read_bytes()))
                with self.assertRaises(ValueError):
                    audit.compare(self.old, self.new, authority='frozen', schema=0)

    def test_baseline_manifest_must_describe_its_own_publication(self):
        # A canonical v0.1.10 manifest whose hashes describe other bytes is not an authority,
        # even when the candidate carries the same changed bytes.
        for root in (self.old, self.new):
            shutil.rmtree(root, ignore_errors=True)
        self.pair(0)
        for root in (self.old, self.new):
            (root/'api/gnatdoc.css').write_text('/* changed after publication */')
        with self.assertRaisesRegex(ValueError, 'does not describe its publication'):
            audit.compare(self.old, self.new, authority='frozen', schema=0)

    def test_resealed_unrelated_and_structural_changes_rejected(self):
        for schema in (0, 1, 2):
            for label, change, message in (
                    ('page byte', lambda r: (r/PAGE).write_text((r/PAGE).read_text()+' '), 'unclassified'),
                    ('asset byte', lambda r: (r/'api/gnatdoc.css').write_text('/* other */'), 'unclassified'),
                    ('missing file', lambda r: (r/'api/index.html').unlink(), 'publication file inventory changed'),
                    ('added file', lambda r: (r/'api/extra.html').write_text(''), 'publication file inventory changed')):
                with self.subTest(schema=schema, mutation=label):
                    shutil.rmtree(self.old, ignore_errors=True); shutil.rmtree(self.new, ignore_errors=True)
                    self.pair(schema)
                    change(self.new)
                    if (self.new/audit.MANIFEST).exists() and 'file' not in label:
                        self.reseal(self.new)
                    for authority in ('official', 'frozen'):
                        with self.assertRaisesRegex(ValueError, message):
                            audit.compare(self.old, self.new, authority=authority, schema=schema)

    def test_manipulated_manifest_and_schema_rejected(self):
        self.pair(2)
        path = self.new/audit.MANIFEST
        data = json.loads(path.read_bytes())
        data['counts']['links'] += 1
        path.write_text(canonical(data))
        with self.assertRaisesRegex(ValueError, 'unclassified'):
            audit.compare(self.old, self.new, authority='frozen', schema=2)
        with self.assertRaisesRegex(ValueError, 'unexpected source-view schema'):
            audit.compare(self.old, self.new, authority='frozen', schema=1)

    def test_incorrect_nested_ownership_rejected_even_when_resealed(self):
        self.pair(2)
        path = self.new/audit.MANIFEST
        data = json.loads(path.read_bytes())
        data['source_view']['files'][0]['declarations'][1]['name'] = 'Demo.Sibling.Put'
        path.write_text(canonical(data))
        with self.assertRaisesRegex(ValueError, 'unclassified'):
            audit.compare(self.old, self.new, authority='frozen', schema=2)


SPEC = ('package Demo is\n'
        '   procedure Put;\n'
        '   type Symbol is (A, B);\n'
        "   function Get (Value : Character := Character'('A')) return Symbol;\n"
        '   procedure Reset is null;\n'
        'end Demo;\n')
API = '1'*64+'.html'
ANCHORS = dict(Put='a'*64, Symbol='b'*64, Get='c'*64, Reset='d'*64)
BODY_LINES = dict(Put=2, Get=3)
DECLARED = (('Put', 'procedure', 2, 'procedure Put;'),
            ('Symbol', 'type', 3, 'type Symbol is (A, B);'),
            ('Get', 'function', 4, "function Get (Value : Character := Character'('A')) return Symbol;"),
            ('Reset', 'procedure', 5, 'procedure Reset is null;'))


def span(kind, text):
    return f'<span class="ada-{kind}">{text}</span>'


def snippet(name, *, fixed):
    """GNATdoc's declaration as highlighted before and after the apostrophe fix."""
    k = lambda text: span('keyword', text)
    o = lambda text: span('operator', text)
    if name == 'Get':
        literal = ("Character'" + o('(') + span('character', "'A'") + o(')') if fixed else
                   'Character' + span('character', "'('") + "A'" + o(')'))
        result = (f'<a class="type-reference" href="{API}#{ANCHORS["Symbol"]}" data-type="demo.symbol">Symbol</a>'
                  if fixed else 'Symbol')
        return (k('function') + ' Get ' + o('(') + 'Value ' + o(':') + ' Character ' + o(':=') + ' ' + literal +
                o(')') + ' ' + k('return') + ' ' + result + '\n')
    return {'Put': k('procedure') + ' Put\n',
            'Symbol': k('type') + ' Symbol ' + k('is') + ' ' + o('(') + 'A' + o(',') + ' B' + o(')') + '\n',
            'Reset': k('procedure') + ' Reset ' + k('is') + ' ' + k('null') + '\n'}[name]


def source_link(path, line, label):
    return f'<a class="view-source" target="_top" href="source/src/{path}.html#L{line}">{label}</a>'


def navigation(other, label, first, rows):
    items = ''.join(f'<li><a href="#L{here}">Demo.{name} (line {here})</a> \u2014 '
                    f'<a href="{other}.html#L{there}">{label} at line {there}</a></li>' for name, here, there in rows)
    return (f'<nav aria-label="Ada source correspondence"><p><a href="{other}.html#L{first}">{label}</a></p>' +
            (f'<details><summary>Corresponding operations</summary><ul>{items}</ul></details>' if items else '') +
            '</nav>')


class NewInputs(unittest.TestCase):
    """A v0.1.10-style publication that omits declarations, and the complete v0.1.11 one.

    The expected bytes are written out here, not produced by the comparator.
    """

    INVENTORY = {'Demo': [dict(name=name, kind=kind, line=line, expected=True,
                               category='type' if kind == 'type' else 'subprogram',
                               body=['demo.adb', BODY_LINES[name]] if name in BODY_LINES else None)
                          for name, kind, line, _ in DECLARED]}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.old, self.new = self.root/'old', self.root/'new'
        self.oracle = audit.Oracle(self.INVENTORY, {'Demo': SPEC})

    def write(self, root, version, schema, published, *, fixed):
        shutil.rmtree(root, ignore_errors=True)
        rows = [d for d in DECLARED if d[0] in published]
        linked = [name for name, *_ in rows if name in BODY_LINES]
        page = '<!DOCTYPE html><h1>Demo</h1>'
        if schema:
            page += source_link('demo.ads', 1, 'View specification' if schema == 2 else 'View source')
            if schema == 2:
                page += ' ' + source_link('demo.adb', 1, 'View body')
        page += '<h2>Description</h2>'
        for name, _, line, _ in DECLARED:
            page += f'<h4 id={ANCHORS[name]}>{name}</h4>'
            if schema and name in published:
                page += source_link('demo.ads', line, 'View specification' if schema == 2 else 'View source')
                if schema == 2 and name in BODY_LINES:
                    page += ' ' + source_link('demo.adb', BODY_LINES[name], 'View body')
            page += f'<pre class=ada-code-snippet><code>{snippet(name, fixed=fixed)}</code></pre>'
        records = [dict(href=API, kind='package', label='Demo', name='Demo', text='')]
        records += [dict(href=f'{API}#{ANCHORS[name]}', kind='symbol' if kind == 'type' else 'operation',
                         label='Demo.'+name, name='Demo.'+name, text=code+' '+code)
                    for name, kind, _, code in rows]
        records.sort(key=lambda r: (r['name'].lower(), r['kind']))
        search = canonical(dict(schema_version=1, records=records))
        links = ''.join(f'<a href="{r["href"].replace(chr(39), "&#x27;")}" target="document-content" '
                        f'data-search-name="{r["name"]}" data-search-kind="{r["kind"]}"></a>' for r in records)
        files = {'api/'+API: page, 'api/gnatdoc.css': '/* native */', audit.SEARCH: search,
                 audit.INDEX: '<h1>index</h1><div id="documentation-search-authority" hidden data-schema="1" '
                              f'data-sha256="{sha(search.encode())}" data-count="{len(records)}">{links}</div>'}
        view = None
        if schema:
            pre = '<pre class="source-code"><a id="L1">package</a></pre>'
            paired = [(name, line, BODY_LINES[name]) for name, _, line, _ in rows if name in BODY_LINES]
            spec_nav = navigation('demo.adb', 'View body', 1, paired) if schema == 2 else ''
            files['api/source/src/demo.ads.html'] = '<h1>src/demo.ads</h1>' + spec_nav + pre
            entries = [dict(kind='package', name='Demo', anchor=None, line=1)]
            entries += [dict(kind=kind, name='Demo.'+name, anchor=ANCHORS[name], line=line)
                        for name, kind, line, _ in rows]
            view = dict(schema_version=schema, files=[dict(
                package='Demo', source='src/demo.ads', page='api/source/src/demo.ads.html', declarations=entries)])
            if schema == 2:
                for e in entries:
                    short = e['name'].rpartition('.')[2]
                    if e['anchor'] is None or short in BODY_LINES:
                        e.update(body_source='src/demo.adb', body_line=BODY_LINES.get(short, 1))
                    elif short == 'Reset':
                        e['body_omission'] = 'specification-null'
                reverse = [(name, there, here) for name, here, there in paired]
                files['api/source/src/demo.adb.html'] = ('<h1>src/demo.adb</h1>' +
                    navigation('demo.ads', 'View specification', 1, reverse) + pre)
                view['bodies'] = [dict(package='Demo', source='src/demo.adb', page='api/source/src/demo.adb.html',
                                       specification='api/source/src/demo.ads.html')]
        for name, text in files.items():
            (root/name).parent.mkdir(parents=True, exist_ok=True)
            (root/name).write_text(text)
        types = int(fixed)
        counts = dict(linked_types=types, linked_local_types=types, linked_external_types=0, declaration_snippets=4)
        if schema:
            counts['source_links'] = len(view['files'][0]['declarations'])
            if schema == 2:
                entries = view['files'][0]['declarations']
                counts.update(body_operation_links=len(linked),
                              body_operation_omissions=sum('body_omission' in e for e in entries))
        data = dict(enhancer_version=version, project='Demo', counts=counts,
                    output_sha256={n: sha((root/n).read_bytes()) for n in files})
        if view is not None:
            data['source_view'] = view
        (root/audit.MANIFEST).write_text(canonical(data))

    def pair(self, schema):
        self.write(self.old, '0.1.10', schema, ('Put',), fixed=False)
        self.write(self.new, '0.1.11', schema, ('Put', 'Symbol', 'Get', 'Reset'), fixed=True)

    def check(self, schema):
        return audit.compare_new_inputs(self.old, self.new, schema=schema, oracle=self.oracle)

    def reseal(self):
        path = self.new/audit.MANIFEST
        data = json.loads(path.read_bytes())
        data['output_sha256'] = {n: sha((self.new/n).read_bytes()) for n in data['output_sha256']}
        path.write_text(canonical(data))

    def edit(self, name, old, new):
        path = self.new/name
        text = path.read_text()
        self.assertIn(old, text, name)
        path.write_text(text.replace(old, new, 1))

    def manifest(self, change):
        path = self.new/audit.MANIFEST
        data = json.loads(path.read_bytes())
        change(data)
        path.write_text(canonical(data))

    def test_independently_proven_additions_are_permitted(self):
        for schema in (0, 1, 2):
            with self.subTest(schema=schema):
                self.pair(schema)
                report = self.check(schema)
                self.assertEqual(report['added_search_records'], 3)
                self.assertEqual(report['preserved_search_records'], 2)
                self.assertEqual([name for _, name, _ in report['added_destinations']],
                                 ['Demo.Get', 'Demo.Reset', 'Demo.Symbol'] if schema else [])
                # The exact retained contract does not permit them.
                with self.assertRaisesRegex(ValueError, 'unclassified'):
                    audit.compare(self.old, self.new, authority='official', schema=schema)

    def test_additions_the_compiler_does_not_prove_are_rejected(self):
        # Every one is in the candidate's own published inventory; that admits nothing.
        rows = self.INVENTORY['Demo']
        for label, inventory, message in (
                ('unknown', [r for r in rows if r['name'] != 'Get'], 'independent compiler inventory'),
                ('not expected', [dict(r, expected=r['name'] != 'Get') for r in rows],
                 'independent compiler inventory'),
                ('wrong line', [dict(r, line=6) if r['name'] == 'Get' else r for r in rows],
                 'independent compiler inventory'),
                ('wrong kind', [dict(r, kind='procedure') if r['name'] == 'Get' else r for r in rows],
                 'independent compiler inventory'),
                ('wrong body', [dict(r, body=['demo.adb', 9]) if r['name'] == 'Get' else r for r in rows],
                 'unproven body')):
            with self.subTest(label):
                self.pair(2)
                self.oracle = audit.Oracle({'Demo': inventory}, {'Demo': SPEC})
                with self.assertRaisesRegex(ValueError, message):
                    self.check(2)

    def test_previous_destinations_cannot_be_lost_moved_or_reassigned(self):
        for label, change in (('moved', lambda e: e.update(line=5)), ('reassigned', lambda e: e.update(anchor='e'*64)),
                              ('body', lambda e: e.update(body_line=3)), ('lost', None)):
            with self.subTest(label):
                self.pair(2)
                entries = lambda d: d['source_view']['files'][0]['declarations']
                self.manifest(lambda d: entries(d).__delitem__(1) if change is None else change(entries(d)[1]))
                with self.assertRaisesRegex(ValueError, 'lost, moved or reassigned'):
                    self.check(2)

    def test_altered_additions_are_rejected(self):
        def entry(name, **changes):
            return lambda d: next(e for e in d['source_view']['files'][0]['declarations']
                                  if e['name'] == 'Demo.'+name).update(changes)
        for label, change, message in (
                ('line', entry('Get', line=5), 'independent compiler inventory'),
                ('another declaration', entry('Get', anchor='d'*64), 'duplicate published declaration identity'),
                ('no such section', entry('Get', anchor='e'*64), 'does not denote its native section'),
                ('body', entry('Get', body_line=2), 'unproven body'),
                ('omission', entry('Reset', body_omission='unsupported-or-unresolved-profile'), 'unproven body'),
                ('extra field', entry('Symbol', note='x'), 'unclassified fields')):
            with self.subTest(label):
                self.pair(2)
                self.manifest(change)
                with self.assertRaisesRegex(ValueError, message):
                    self.check(2)

    def test_unrelated_publication_changes_are_rejected_even_when_resealed(self):
        source, page = 'api/source/src/demo.ads.html', 'api/'+API
        for label, name, old, new, message in (
                ('native text', page, '<h2>Description</h2>', '<h2>Descriptions</h2>', 'native page text changed'),
                ('native markup', page, '<h2>Description</h2>', '<h2 hidden>Description</h2>', 'native page text changed'),
                ('code text', page, ' Put\n', ' Pot\n', 'native page text changed'),
                ('code element', page, ' Put\n', ' <b>Put</b>\n', 'unclassified native code markup'),
                ('invalid span', page, ' Put\n', ' ' + span('keyword', 'Put Put')[:0] + span('number', 'Put') + '\n',
                 'unclassified native code markup'),
                ('highlighting', page, span('keyword', 'procedure'), 'procedure', 'unrelated highlighting change'),
                ('type link lost', page, 'data-type="demo.symbol"', 'data-type="demo.other"',
                 'added type link is not a compiler-proven type'),
                ('redirected link', page, 'demo.adb.html#L3', 'demo.adb.html#L2', 'source links are not exactly'),
                ('extra link', page, '<h2>', source_link('demo.ads', 1, 'View specification') + '<h2>',
                 'source links are not exactly'),
                ('correspondence', source, 'at line 3', 'at line 2', 'correspondence is not that'),
                ('source text', source, '>package<', '>packagf<', 'published source text changed'),
                ('index page', audit.INDEX, '<h1>index</h1>', '<h1>Index</h1>', 'index page differs'),
                ('asset', 'api/gnatdoc.css', 'native', 'altered', 'unclassified publication delta'),
                ('search text', audit.SEARCH, 'return Symbol; function', 'return Symbol;; function',
                 'does not describe its declaration'),
                ('search destination', audit.SEARCH, '#'+ANCHORS['Get'], '#'+ANCHORS['Put'], 'search records'),
                ('lost record', audit.SEARCH, '"name": "Demo.Put"', '"name": "Demo.Pot"', 'search record was lost')):
            with self.subTest(label):
                self.pair(2)
                self.edit(name, old, new)
                self.reseal()
                with self.assertRaisesRegex(ValueError, message):
                    self.check(2)

    def test_manifest_changes_beyond_the_verified_additions_are_rejected(self):
        for label, change, message in (
                ('field', lambda d: d.update(project='Other'), 'unclassified v0.1.11 manifest delta'),
                ('count', lambda d: d['counts'].update(source_links=99), 'manifest counts'),
                ('new count', lambda d: d['counts'].update(extra=1), 'manifest counts'),
                ('hash list', lambda d: d['output_sha256'].pop('api/gnatdoc.css'), 'does not describe'),
                ('source inventory', lambda d: d['source_view']['files'][0].update(source='src/other.ads'),
                 'source inventory changed'),
                ('version', lambda d: d.update(enhancer_version='0.1.12'), 'unexpected baseline/candidate version')):
            with self.subTest(label):
                self.pair(2)
                self.manifest(change)
                with self.assertRaisesRegex(ValueError, message):
                    self.check(2)

    def test_missing_additional_and_stale_files_rejected(self):
        for label, change, message in (
                ('missing', lambda: (self.new/'api/gnatdoc.css').unlink(), 'publication file inventory changed'),
                ('additional', lambda: (self.new/'api/extra.html').write_text(''), 'publication file inventory changed'),
                ('stale', lambda: self.edit('api/'+API, '<h2>', '\n<h2>'), 'does not describe its publication')):
            with self.subTest(label):
                self.pair(2)
                change()
                with self.assertRaisesRegex(ValueError, message):
                    self.check(2)


class ControlConstruction(unittest.TestCase):
    """qualifier.controls() builds every mutation it names; the comparators themselves are tested above.

    The synthetic publications hold only what the mutations need to apply.
    """

    DECLARATIONS = ('Identifier_Controls.Put_Open', 'Qualified_Literals.Put_Space', 'Character_Defaults.Get',
                    'Entity_Kinds.Reset')

    def publication(self, root, files, **data):
        for name, text in files.items():
            (root/name).parent.mkdir(parents=True, exist_ok=True)
            (root/name).write_text(text)
        data['output_sha256'] = {n: sha((root/n).read_bytes()) for n in files}
        (root/audit.MANIFEST).write_text(canonical(data))

    def workspace(self, work):
        for name, version in (('feature-main', '0.1.10'), ('release-0111', '0.1.11')):
            self.publication(work/name/'core/site', {'api/page.html': '<h1>Core</h1>'},
                             enhancer_version=version, counts=dict(public_packages=1))
        nested = [dict(package=p, declarations=[dict(name=p+'.Run', line=9)]) for p in ('Probe.Left', 'Probe.Right')]
        for who in ('frozen', 'candidate'):
            self.publication(work/'new/nested-combined-2'/who/'site', {'api/page.html': '<h1>Probe</h1>'},
                             source_view=dict(files=[dict(nested_packages=nested)]))
        files = {'api/page.html': '<h1>Character_Defaults</h1><h2>Description</h2>character_defaults.adb.html#L11',
                 'api/gnatdoc-search-index.json': '"Identifier_Controls.Put_Open" function Get return',
                 'api/source/src/character_defaults.ads.html': 'at line 11 Put',
                 'api/index.html': '<title>API</title><body>', 'api/gnatdoc.css': 'a {}'}  # GNATdoc omits </body>.
        view = dict(files=[dict(declarations=[dict(name=n, line=7) for n in self.DECLARATIONS])])
        for who in ('official', 'candidate'):
            self.publication(work/'new/character-literals-2'/who/'site', files, counts=dict(linked_types=1),
                             source_view=view)

    def test_every_control_is_built_and_changes_its_publication(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        work = Path(tmp.name)
        self.workspace(work)
        sources, built, copytree = {}, {}, shutil.copytree

        def copy(source, target, *args, **kwargs):
            if Path(target).parent == work/'controls':
                sources[Path(target).name] = qualifier.tree(source)
            return copytree(source, target, *args, **kwargs)

        def record(label, message, action, found):
            built[label] = found[label] = message

        with patch.object(qualifier, 'character_inputs', lambda *a: {'character-literals': (None,)*4}), \
                patch.object(qualifier, 'runtime_controls', lambda *a: {}), \
                patch.object(qualifier.shutil, 'copytree', copy), patch.object(qualifier, 'expect', record):
            qualifier.controls(work, work, work)
        self.assertEqual(len(built), 22)
        self.assertEqual(sources.keys(), built.keys())
        for label, source in sources.items():
            self.assertNotEqual(qualifier.tree(work/'controls'/label), source, label)

        def declarations(site):
            return json.loads((site/audit.MANIFEST).read_bytes())['source_view']['files'][0]['declarations']
        base = declarations(work/'new/character-literals-2/candidate/site')
        for label, index, change in (
                ('moved-official-destination', 0, dict(line=1)),
                ('unauthorized-addition', 1, dict(name='Qualified_Literals.Put_Forged')),
                ('addition-at-wrong-line', 1, dict(line=1)),
                ('addition-with-wrong-body', 2, dict(body_line=5)),
                ('addition-with-wrong-omission', 3, dict(body_omission='unsupported-or-unresolved-profile'))):
            expected = [dict(e) for e in base]
            expected[index].update(change)
            self.assertEqual(declarations(work/'controls'/label), expected, label)
        self.assertEqual(built['unauthorized-addition'],
                         'added declaration is not in the independent compiler inventory')


@unittest.skipIf(shutil.which('git') is None, 'git is required')
class HistoricalGates(unittest.TestCase):
    """The v0.1.10 gates are unchanged and run only on the exact pinned successor."""

    # Their committed bytes at frozen main f203d5d.
    UNCHANGED = {
        'qualify_release_019_0110.py': 'c51f2f3c5f33548b6d6843e39f7088d772924f6c06e7456c680ec02f13f2e46f',
        'compare_release_019_0110.py': 'c2e7fdf8b07842c980cd8c304e1a30910af052c4ccdeb0d1da725e168f78b154',
        'release_0110_authorities.py': '56740b5b0ca4ed0b1ed4d49f26516c5ceefdd66fe502b400a3db42c75cf90ac1'}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.successor = self.root/'successor'
        (self.successor/'src').mkdir(parents=True)
        self.identity = (authorities.FROZEN, authorities.TREE)
        self.status, self.launched = b'', []

    def git(self, root, *args):
        self.assertEqual(Path(root), self.successor)
        return ('\n'.join(self.identity)+'\n').encode() if args[0] == 'rev-parse' else self.status

    def launch(self, command, **options):
        self.launched.append((command, options))

    def run_gates(self):
        with patch.object(authorities, 'git', self.git), patch.object(authorities, 'check_inputs', lambda root: {}), \
                patch.object(historical_runner.subprocess, 'run', self.launch), patch('builtins.print'):
            historical_runner.run(self.successor, self.root/'release', self.root/'replay', self.root/'work',
                                  self.root/'feature', self.root/'previous', self.root/'python')

    def test_gate_sources_are_unchanged(self):
        scripts = Path(__file__).resolve().parents[1]/'scripts'
        for name, digest in self.UNCHANGED.items():
            with self.subTest(name):
                self.assertEqual(sha((scripts/name).read_bytes().replace(b'\r\n', b'\n')), digest)

    def test_incorrect_successor_identities_are_rejected_before_any_gate(self):
        for label, identity, status, message in (
                ('commit', ('0'*40, authorities.TREE), b'', 'wrong frozen'),
                ('tree', (authorities.FROZEN, '0'*40), b'', 'wrong frozen'),
                ('release candidate', (historical.RELEASE, historical.RELEASE_TREE), b'', 'wrong frozen'),
                ('dirty', (authorities.FROZEN, authorities.TREE), b'?? stray\n', 'dirty frozen')):
            with self.subTest(label):
                self.identity, self.status = identity, status
                with self.assertRaisesRegex(ValueError, message):
                    self.run_gates()
                self.assertEqual(self.launched, [])
                self.assertFalse((self.root/'work').exists())

    def test_both_gates_run_the_successors_own_scripts_and_engine(self):
        self.run_gates()
        flags = ['-O'] if sys.flags.optimize else []
        expected = ['qualify_release_019_0110.py', 'qualify_nested_legacy.py']
        for (command, options), name in zip(self.launched, expected, strict=True):
            self.assertEqual(command[:2+len(flags)+1],
                             [sys.executable, '-B', *flags, str(self.successor/'scripts'/name)])
            self.assertEqual(options['env']['PYTHONPATH'], str(self.successor/'src'))
            self.assertIs(options['check'], True)
            self.assertEqual(command[command.index('--repository')+1], str(self.successor))
        successor, nested_retained = (command for command, _ in self.launched)
        self.assertEqual(successor[successor.index('--release-candidate')+1], str(self.root/'release'))
        self.assertEqual(nested_retained[nested_retained.index('--baseline')+1], str(self.root/'replay'))


class RetainedNestedComparison(Publications):
    """qualify_nested_legacy: bytes for v0.1.10, the one version line for v0.1.11."""

    def profile(self, engine):
        return nested.compare_profile(self.old, self.new, engine, 'core/site')

    def test_v0110_engine_still_requires_exact_bytes(self):
        self.write(self.old, '0.1.10', 0)
        for label, change in (('version transition', lambda: self.write(self.new, '0.1.11', 0)),
                              ('one byte', lambda: (self.new/'api/gnatdoc.css').write_text('/* native */ ')),
                              ('additional', lambda: (self.new/'api/extra.html').write_text('')),
                              ('missing', lambda: (self.new/'api/index.html').unlink())):
            with self.subTest(label):
                shutil.rmtree(self.new, ignore_errors=True)
                self.write(self.new, '0.1.10', 0)
                change()
                with self.assertRaisesRegex(ValueError, 'retained legacy publication changed: core/site'):
                    self.profile('0.1.10')
        shutil.rmtree(self.new)
        self.write(self.new, '0.1.10', 0)
        self.assertTrue(self.profile('0.1.10')['bytes_identical'])

    def test_v0111_engine_allows_only_the_version_line(self):
        self.pair(0)
        self.assertEqual(self.profile('0.1.11')['version_only'], ['0.1.10', '0.1.11'])

    def test_incorrect_version_identities_are_rejected(self):
        for old, new in (('0.1.10', '0.1.10'), ('0.1.10', '0.1.12'), ('0.1.9', '0.1.11'), ('0.1.11', '0.1.11')):
            with self.subTest(baseline=old, candidate=new):
                self.write(self.old, old, 0)
                self.write(self.new, new, 0)
                with self.assertRaisesRegex(ValueError, 'unexpected baseline/candidate version'):
                    self.profile('0.1.11')

    def test_no_other_engine_version_has_a_contract(self):
        for engine in ('0.1.9', '0.1.12', '0.2.0'):
            self.pair(0)
            with self.subTest(engine), self.assertRaisesRegex(ValueError, 'no retained publication contract'):
                self.profile(engine)

    def test_unrelated_changes_are_rejected_with_recomputed_hashes(self):
        def manifest_field(root):
            data = json.loads((root/audit.MANIFEST).read_bytes())
            (root/audit.MANIFEST).write_text(canonical(dict(data, project='Other')))
        for label, change, message in (
                ('manifest field', manifest_field, 'unclassified'),
                ('html', lambda r: (r/PAGE).write_text((r/PAGE).read_text()+' '), 'unclassified'),
                ('missing', lambda r: (r/'api/index.html').unlink(), 'publication file inventory changed'),
                ('additional', lambda r: (r/'api/extra.html').write_text(''), 'publication file inventory changed')):
            with self.subTest(label):
                shutil.rmtree(self.new, ignore_errors=True)
                self.pair(0)
                change(self.new)
                if label in ('manifest field', 'html'):
                    self.reseal(self.new)
                with self.assertRaisesRegex(ValueError, message):
                    self.profile('0.1.11')

    def test_complete_run_binds_the_engine_and_compares_all_17_profiles(self):
        def replay(root, version):
            for number in range(17):
                self.write(root/f'p{number}'/'site', version, 0)
        replay(self.root/'baseline', '0.1.10')
        for engine in ('0.1.10', '0.1.11'):
            workspace = self.root/f'work-{engine}'

            def rendered(repository, target, variant):
                replay(target/variant, engine)
                return [f'p{number}' for number in range(17)]
            bound = []
            with self.subTest(engine), patch.object(nested, '__version__', engine), \
                    patch.object(nested, 'check_engine', bound.append), \
                    patch.object(nested, 'profiles', rendered), patch('builtins.print'):
                nested.run(self.root, self.root/'baseline', workspace)
                report = json.loads((workspace/'qualification.json').read_bytes())
                self.assertEqual(len(report), 17)
                self.assertEqual({r['bytes_identical'] for r in report.values()}, {engine == '0.1.10'})
                self.assertEqual(bound, [self.root] if engine == '0.1.11' else [])


class WorkflowAuthorities(unittest.TestCase):
    """CI gives each advanced gate the authorities that its own script accepts."""

    # Published script -> official wheel environment (SOURCE-RETURN-001 keeps v0.1.9).
    GATES = {'qualify_expression_compatibility.py': 'official-0110-env',
             'qualify_source_view.py': 'official-0110-env',
             'qualify_source_return.py': 'body-019-env'}

    def test_published_source_gates_receive_frozen_main_and_the_matching_wheel(self):
        workflow = (Path(__file__).resolve().parents[1]/'.github/workflows/ci.yml').read_text()
        worktrees = dict(re.findall(r'worktree add --detach "\$RUNNER_TEMP/([\w.-]+)" ([0-9a-f]{40})', workflow))
        variables, found = {}, []

        def expand(text):
            return re.sub(r'"?\$(?:\{(\w+)(?:\[@\])?\}|(\w+))"?',
                          lambda m: variables.get(m[1] or m[2], m[0]), text)

        for line in workflow.replace('\\\n', ' ').split('\n'):
            line = line.strip()
            assigned = re.fullmatch(r'(\w+)=(\(.*\)|"[^"]*")', line)
            if assigned:
                variables[assigned[1]] = expand(assigned[2].removeprefix('(').removesuffix(')'))
                continue
            gate = re.search(r'python (?:-O )?"?\$published/scripts/(qualify_\w+\.py)"? ', line)
            if gate is None or gate[1] not in self.GATES:
                continue
            command = expand(line)
            frozen = re.findall(r'--frozen-main "?\$RUNNER_TEMP/([\w.-]+)', command)
            python = re.findall(r'--(?:baseline|official)-python "?\$RUNNER_TEMP/([\w.-]+)/', command)
            self.assertEqual(worktrees['published-0111'], development.PUBLISHED)
            self.assertTrue(line.startswith('PYTHONPATH="$published/src" '), line)
            self.assertEqual(variables['published'], '"$RUNNER_TEMP/published-0111"')
            self.assertEqual(([worktrees.get(n) for n in frozen], python),
                             ([authorities.FROZEN], [self.GATES[gate[1]]]), line)
            found.append(gate[1])
        self.assertCountEqual(found, [*self.GATES, 'qualify_expression_compatibility.py'])

    def test_release_and_retained_profile_gates_use_published_worktree(self):
        workflow = (Path(__file__).resolve().parents[1]/'.github/workflows/ci.yml').read_text()
        worktree = '$RUNNER_TEMP/examples-release-0111'
        jobs = dict(re.findall(r'^  ([\w-]+):\n(.*?)(?=^  [\w-]+:\n|\Z)', workflow, re.M | re.S))
        retained_job = jobs['examples-replay-qualification']
        current_job = jobs['examples-current-release']
        checkout = f'git worktree add --detach "{worktree}" {development.PUBLISHED}'
        self.assertEqual(re.findall(rf'^\s*(git worktree add --detach "{re.escape(worktree)}" .+)$',
                                    workflow, re.M), [checkout])
        self.assertIn("        if: matrix.gate == 'retained'\n"
                      '        run: *examples_release_environment\n'
                      '      - name: Check out the immutable published v0.1.11 authority\n'
                      "        if: matrix.gate == 'retained'\n"
                      f'        run: &examples_published_0111 |\n          {checkout}\n', retained_job)
        self.assertIn('      - name: Check out the immutable published v0.1.11 authority\n'
                      '        run: *examples_published_0111\n', current_job)
        self.assertLess(current_job.index('run: *examples_release_environment'),
                        current_job.index('run: *examples_published_0111'))
        for job in (retained_job, current_job):
            self.assertIn('        mode: [normal, optimized]\n', job)
        gate = [line for line in workflow.splitlines() if '/scripts/qualify_release_0110_0111.py' in line]
        self.assertEqual(len(gate), 1)
        self.assertLess(current_job.index('run: *examples_published_0111'), current_job.index(gate[0]))
        self.assertIn('          mode: ${{ matrix.mode }}\n', current_job)
        self.assertIn('          flags=(); [[ $mode == normal ]] || flags=(-O)\n' + gate[0], current_job)
        for part in (f'PYTHONPATH="{worktree}/src"', f'--repository "{worktree}"',
                     f'"$RUNNER_TEMP/release-parity-env/bin/python" -B "${{flags[@]}}" '
                     f'"{worktree}/scripts/qualify_release_0110_0111.py"',
                     '--workspace "$RUNNER_TEMP/release-0111-$mode"',
                     '--frozen-main "$RUNNER_TEMP/examples-release-0111-main"',
                     '--official-python "$RUNNER_TEMP/official-0110-env/bin/python"',
                     '--official-sdist "$RUNNER_TEMP/official-0110/ada_gnatdoc_enhancer-0.1.10.tar.gz"'):
            self.assertIn(part, gate[0])
        self.assertIn(f'git worktree add --detach "$RUNNER_TEMP/examples-release-0111-main" '
                      f'{authorities.FROZEN}\n', current_job)
        retained = [line for line in workflow.splitlines() if '/scripts/qualify_nested_legacy.py' in line]
        self.assertEqual(len(retained), 2)
        for mode, flags, suffix in (('normal', '-B', ''), ('optimized', '-B -O', '-optimized')):
            with self.subTest(mode=mode):
                command = (f'          PYTHONPATH="$published/src" "$RUNNER_TEMP/release-parity-env/bin/python" '
                           f'{flags} "$published/scripts/qualify_nested_legacy.py" --repository "$published" '
                           '--baseline "$RUNNER_TEMP/release-0110-sites/candidate" '
                           f'--workspace "$RUNNER_TEMP/nested-retained{suffix}"')
                self.assertIn(f"        if: matrix.gate == 'retained' && matrix.mode == '{mode}'\n"
                              f'        run: |\n          published="{worktree}"\n{command}\n', retained_job)
                self.assertLess(retained_job.index(checkout), retained_job.index(command))


def published_0112(root, name):
    """Digest in published v0.1.12: where a later classification starts, else this tree's."""
    for _, files in next_development.SUCCESSORS:
        if name in files:
            return files[name][0]
    return sha((root/name).read_bytes())


class PinnedAuthorities(unittest.TestCase):
    def test_development_classification_matches_the_shipped_runtime(self):
        root = Path(__file__).resolve().parents[1]
        self.assertEqual((development.PUBLISHED, development.PUBLISHED_TREE),
                         ('fab97ae8fa546f82cdf2fe3b0e4b59b89f1b0c8e', '5df2841f4abdf8242dfcd07dc9835862c367c69b'))
        final = {name: after for _, files in development.SUCCESSORS for name, (_, after) in files.items()}
        self.assertEqual(set(final), {'pyproject.toml', 'src/ada_gnatdoc_enhancer/__init__.py',
                                      'src/ada_gnatdoc_enhancer/generic_instances.py',
                                      'src/ada_gnatdoc_enhancer/instance_references.py'})
        for name, after in final.items():
            self.assertEqual(published_0112(root, name), after, name)

    def test_identities_are_pinned_independently_of_the_candidate(self):
        self.assertEqual((authorities.RELEASED, authorities.CANDIDATE), ('0.1.10', '0.1.11'))
        self.assertEqual((authorities.FROZEN, authorities.TREE),
                         ('f203d5d62efe9a7e1b52b68b605676a3bd9f4953', '441f02e0c688b5d18aa682dccdec21d909342914'))
        self.assertEqual((authorities.OFFICIAL_COMMIT, authorities.OFFICIAL_TREE, authorities.OFFICIAL_TAG),
                         ('9dbc8bc91a0f916d033c62a5f2e106bf44036e2a', '75b4918e6a66670fd7ce1181ed208ca6f93043b9',
                          'e4f686ba80b6514e62de655d40756258643b2dcd'))
        self.assertEqual(authorities.OFFICIAL_WHEEL,
                         'a330ad5f13ebef89032af80ea6ce170caf4ce78ea0e845e32d4659807ec1c553')
        self.assertEqual(authorities.OFFICIAL_SDIST,
                         '136addc931f5124abe8d1ff1bb3fa8647f745bb31b3130c01cbad8e215e0dc42')
        self.assertIn(repr(authorities.OFFICIAL_WHEEL), authorities.OFFICIAL_CHECK)
        self.assertIn(repr('0.1.10'), authorities.OFFICIAL_CHECK)

    def test_historical_v0110_authorities_are_unchanged(self):
        self.assertEqual((historical.RELEASED, historical.CANDIDATE), ('0.1.9', '0.1.10'))
        self.assertEqual((historical.RELEASE, historical.RELEASE_TREE),
                         ('9dbc8bc91a0f916d033c62a5f2e106bf44036e2a', '75b4918e6a66670fd7ce1181ed208ca6f93043b9'))
        self.assertEqual([change for change, _ in historical.SUCCESSORS],
                         ['GNATDOC-PUBLICATION-005', 'GNATDOC-PUBLICATION-006'])

    def test_official_sdist_must_be_the_pinned_bytes(self):
        # A well-formed sdist with the official layout but other bytes, so only the digest can reject it.
        import tarfile
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp)/'pin_source_view.py'
            script.write_text('# forged pin script\n')
            forged = Path(tmp)/'ada_gnatdoc_enhancer-0.1.10.tar.gz'
            with tarfile.open(forged, 'w:gz') as archive:
                archive.add(script, 'ada_gnatdoc_enhancer-0.1.10/scripts/pin_source_view.py')
            with self.assertRaisesRegex(ValueError, 'not the official v0.1.10 sdist'):
                qualifier.extract_official_sdist(forged, Path(tmp)/'work')
            self.assertFalse((Path(tmp)/'work').exists())

    def test_frozen_import_check_rejects_wrong_source_even_at_same_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            frozen, other = Path(tmp)/'frozen', Path(tmp)/'other'
            code = authorities.frozen_check(frozen)
            module = type(sys)('ada_gnatdoc_enhancer')
            with patch.dict(sys.modules, {'ada_gnatdoc_enhancer': module}):
                module.__version__ = '0.1.10'
                module.__file__ = str(other/'src/ada_gnatdoc_enhancer/__init__.py')
                with self.assertRaisesRegex(ValueError, 'wrong frozen'):
                    exec(code, {})
                module.__file__ = str(frozen/'src/ada_gnatdoc_enhancer/__init__.py')
                exec(code, {})
                module.__version__ = '0.1.11'
                with self.assertRaisesRegex(ValueError, 'wrong frozen'):
                    exec(code, {})

    def test_render_requires_exactly_one_authority(self):
        for engines in ({}, {'official': Path('a'), 'frozen': Path('b')}):
            with self.subTest(engines=sorted(engines)), self.assertRaisesRegex(ValueError, 'exactly one'):
                authorities.render('pass', Path('.'), **engines)


@unittest.skipIf(shutil.which('git') is None, 'git is required')
class RuntimeSubject(unittest.TestCase):
    INIT = 'src/ada_gnatdoc_enhancer/__init__.py'
    INVENTORY = 'src/ada_gnatdoc_enhancer/inventory.py'

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.frozen = self.tree('frozen', '0.1.10')
        self.dirty = set()

    def tree(self, name, version, changes=None):
        root = self.root/name
        files = {'pyproject.toml': f'[project]\nname = "ada-gnatdoc-enhancer"\nversion = "{version}"\n',
                 self.INIT: f'"""Enhancer."""\n__version__ = "{version}"\n', self.INVENTORY: 'INVENTORY = 1\n',
                 'README.md': 'not runtime\n', **(changes or {})}
        for path, text in files.items():
            if text is not None:
                (root/path).parent.mkdir(parents=True, exist_ok=True)
                (root/path).write_text(text)
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        subprocess.run(['git', '-C', str(root), 'add', '-A'], check=True)
        subprocess.run(['git', '-C', str(root), '-c', 'user.name=test', '-c', 'user.email=test@example.com',
                        '-c', 'commit.gpgsign=false', 'commit', '-q', '-m', name], check=True)
        return root

    def git(self, root, *args):
        if args[0] == 'rev-parse':
            identity = (authorities.FROZEN, authorities.TREE) if Path(root) == self.frozen else ('0'*40, '1'*40)
            return '\n'.join(identity).encode() + b'\n'
        if args[0] == 'status':
            return b'?? stray\n' if Path(root) in self.dirty else b''
        return subprocess.check_output(['git', '-C', str(root), *args])

    def run_check(self, check, *args):
        with patch.object(authorities, 'git', self.git), patch.object(historical, 'git', self.git):
            return check(*args)

    def test_candidate_runtime_is_exactly_the_version_lines(self):
        report = self.run_check(authorities.check_runtime, self.frozen, self.tree('candidate', '0.1.11'))
        self.assertEqual(report['version_lines'], ['pyproject.toml', self.INIT])
        # A non-runtime file is outside the comparison.
        self.run_check(authorities.check_runtime, self.frozen, self.tree('docs', '0.1.11', {'README.md': 'other\n'}))

    def test_development_binds_the_published_baseline_and_classifies_only_exact_changes(self):
        release = self.tree('published', '0.1.11')
        candidate = self.tree('development', '0.1.11', {self.INVENTORY: 'INVENTORY = 2\n'})
        classification = (('feature', {self.INVENTORY: (sha(b'INVENTORY = 1\n'), sha(b'INVENTORY = 2\n'))}),)
        with patch.object(development, 'SUCCESSORS', classification):
            with self.assertRaisesRegex(ValueError, 'wrong published v0.1.11 commit/tree'):
                development.check_development(release, candidate)
            commit, tree = historical.git(release, 'rev-parse', 'HEAD', 'HEAD^{tree}').decode().splitlines()
            with patch.object(development, 'PUBLISHED', commit), patch.object(development, 'PUBLISHED_TREE', tree):
                development.check_development(release, candidate)
                with self.assertRaisesRegex(ValueError, 'unclassified runtime package delta'):
                    development.check_development(release, self.tree('wrong', '0.1.11'))
                with self.assertRaisesRegex(ValueError, 'unclassified runtime package delta'):
                    development.check_development(release, self.tree('version', '0.1.12', {
                        self.INVENTORY: 'INVENTORY = 2\n'}))
                (release/'README.md').write_text('dirty baseline\n')
                with self.assertRaisesRegex(ValueError, 'dirty v0.1.11 candidate'):
                    development.check_development(release, candidate)

    def test_development_ledger_ends_at_exactly_this_trees_runtime(self):
        root = Path(__file__).resolve().parents[1]
        final = {}
        for change, files in development.SUCCESSORS:
            for name, (before, after) in files.items():
                # Each entry continues the previous one; no entry may skip bytes.
                self.assertEqual(final.setdefault(name, before), before, change)
                final[name] = after
        self.assertEqual(sorted(final), ['pyproject.toml', 'src/ada_gnatdoc_enhancer/__init__.py',
                                         'src/ada_gnatdoc_enhancer/generic_instances.py',
                                         'src/ada_gnatdoc_enhancer/instance_references.py'])
        for name, after in final.items():
            self.assertEqual(published_0112(root, name), after, name)

    def test_current_classification_continues_the_published_v0112_runtime(self):
        root = Path(__file__).resolve().parents[1]
        self.assertEqual((next_development.PUBLISHED, next_development.PUBLISHED_TREE),
                         ('61e9714f9ccd45c387488db8dc9c66e91e2f060f', 'c31fd513bd9483e2aa98ed1f2aa6e68885d8419e'))
        final = {}
        for change, files in next_development.SUCCESSORS:
            for name, (before, after) in files.items():
                self.assertEqual(final.setdefault(name, before), before, change)
                final[name] = after
        self.assertNotIn('pyproject.toml', final)
        self.assertNotIn('src/ada_gnatdoc_enhancer/__init__.py', final)
        for name, after in final.items():
            self.assertEqual(sha((root/name).read_bytes()), after, name)

    def test_development_rejects_substituted_and_additional_runtime_changes(self):
        release = self.tree('published', '0.1.11')
        steps = [f'INVENTORY = {n}\n' for n in (1, 2, 3)]
        chain = tuple((f'step-{n}', {self.INVENTORY: (sha(steps[n].encode()), sha(steps[n+1].encode()))})
                      for n in (0, 1))
        commit, tree = historical.git(release, 'rev-parse', 'HEAD', 'HEAD^{tree}').decode().splitlines()

        def check(candidate):
            with patch.object(development, 'SUCCESSORS', chain), patch.object(development, 'PUBLISHED', commit), \
                    patch.object(development, 'PUBLISHED_TREE', tree):
                development.check_development(release, candidate)

        check(self.tree('corrected', '0.1.11', {self.INVENTORY: steps[2]}))
        for label, changes, message in (
                ('uncorrected', {self.INVENTORY: steps[1]}, 'delta: '+self.INVENTORY),
                ('substituted', {self.INVENTORY: 'INVENTORY = 4\n'}, 'delta: '+self.INVENTORY),
                ('additional', {self.INVENTORY: steps[2], self.INIT: 'X = 1\n'}, 'delta: '+self.INIT),
                ('added', {self.INVENTORY: steps[2], 'src/ada_gnatdoc_enhancer/extra.py': ''},
                 'unclassified runtime package inventory change')):
            with self.subTest(label), self.assertRaisesRegex(ValueError, message):
                check(self.tree(label, '0.1.11', changes))
        for label, name, ignore, message in (
                ('modified', self.INIT, False, 'uncommitted runtime modification'),
                ('untracked', 'src/ada_gnatdoc_enhancer/stray.py', False, 'unexpected runtime input'),
                ('ignored', 'src/ada_gnatdoc_enhancer/hidden.py', True, 'unexpected runtime input')):
            with self.subTest(label):
                candidate = self.tree('dirty-'+label, '0.1.11', {self.INVENTORY: steps[2]})
                if ignore:
                    (candidate/'.git/info/exclude').write_text('hidden.py\n')
                (candidate/name).write_text('X = 1\n')
                with self.assertRaisesRegex(ValueError, message):
                    check(candidate)

    def test_any_other_runtime_delta_is_unclassified(self):
        for name, version, changes, message in (
                ('byte', '0.1.11', {self.INVENTORY: 'INVENTORY = 1 \n'}, 'delta: '+self.INVENTORY),
                ('not advanced', '0.1.10', {}, 'delta: pyproject.toml'),
                ('skipped version', '0.1.12', {}, 'delta: pyproject.toml'),
                ('extra init change', '0.1.11', {self.INIT: '"""Enhancer."""\n__version__ = "0.1.11"\nX = 1\n'},
                 'delta: '+self.INIT),
                ('added', '0.1.11', {'src/ada_gnatdoc_enhancer/extra.py': ''}, 'inventory changed'),
                ('removed', '0.1.11', {self.INVENTORY: None}, 'inventory changed'),
                ('outside package', '0.1.11', {'src/sitecustomize.py': ''}, 'inventory changed')):
            with self.subTest(name), self.assertRaisesRegex(ValueError, message):
                self.run_check(authorities.check_runtime, self.frozen,
                               self.tree(name.replace(' ', '-'), version, changes))

    def test_frozen_authority_must_be_pinned_clean_and_unmodified_on_disk(self):
        self.run_check(authorities.check_frozen, self.frozen)
        with self.assertRaisesRegex(ValueError, 'unknown frozen main'):
            self.run_check(authorities.check_frozen, self.frozen, historical.FROZEN, historical.TREE)
        self.dirty.add(self.frozen)
        with self.assertRaisesRegex(ValueError, 'dirty frozen'):
            self.run_check(authorities.check_frozen, self.frozen)
        self.dirty.clear()
        (self.frozen/self.INVENTORY).write_text('INVENTORY = 2\n')
        with self.assertRaisesRegex(ValueError, 'uncommitted runtime modification'):
            self.run_check(authorities.check_frozen, self.frozen)

    def test_candidate_runtime_inputs_are_complete_and_committed(self):
        candidate = self.tree('candidate', '0.1.11')
        self.run_check(authorities.check_candidate, candidate)
        for label, change, message in (
                ('untracked module', lambda: (candidate/'src/ada_gnatdoc_enhancer/stray.py').write_text('X = 1\n'),
                 'unexpected runtime input'),
                ('missing module', lambda: (candidate/self.INVENTORY).unlink(), 'committed runtime input missing'),
                ('packaging', lambda: (candidate/'setup.py').write_text(''), 'unexpected packaging configuration')):
            with self.subTest(label):
                subprocess.run(['git', '-C', str(candidate), 'checkout', '-q', '--', '.'], check=True)
                subprocess.run(['git', '-C', str(candidate), 'clean', '-qfdx'], check=True)
                change()
                with self.assertRaisesRegex(ValueError, message):
                    self.run_check(authorities.check_candidate, candidate)
        self.dirty.add(candidate)
        with self.assertRaisesRegex(ValueError, 'dirty v0.1.11 candidate'):
            self.run_check(authorities.check_candidate, candidate)

    def test_engine_must_be_the_repository_candidate(self):
        candidate = self.tree('candidate', '0.1.11')
        module = type(sys)('ada_gnatdoc_enhancer')
        with patch.dict(sys.modules, {'ada_gnatdoc_enhancer': module}):
            module.__version__, module.__file__ = '0.1.11', str(candidate/self.INIT)
            authorities.check_engine(candidate)
            with self.assertRaisesRegex(ValueError, 'not imported from the qualified repository'):
                authorities.check_engine(self.frozen)
            module.__version__ = '0.1.10'
            with self.assertRaisesRegex(ValueError, 'wrong candidate version'):
                authorities.check_engine(candidate)

    def test_qualification_binds_subject_before_rendering(self):
        workspace = self.root/'sites'

        def unreachable(*args, **kwargs):
            raise AssertionError('rendered before the subject was bound')

        with patch.object(qualifier, 'check_engine', side_effect=ValueError('refused')), \
                patch.object(qualifier, 'render', unreachable), patch.object(qualifier, 'profiles', unreachable), \
                self.assertRaisesRegex(ValueError, 'refused'):
            qualifier.qualify(self.frozen, workspace, self.frozen, Path(sys.executable), Path('absent.tar.gz'))
        self.assertFalse(workspace.exists())


if __name__ == '__main__':
    unittest.main()
