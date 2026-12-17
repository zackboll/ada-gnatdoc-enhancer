#!/usr/bin/env python3
"""Audit the complete static return-link delta against pinned source and native inputs."""
from __future__ import annotations

import argparse
from dataclasses import replace
from html.parser import HTMLParser
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
from urllib.parse import urljoin

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.util import digest, require, sorted_json
from qualify_source_view import SourceText

LABEL = 'Back to API documentation'
MANIFEST = 'api/presentation.json'
START = '7a4765c7b1e7ce72c07d7055c7d24bc0ff2aa3a7'
START_TREE = '511345ba616a4a814b52d32969b025787ee0c288'
WHEEL = '62089381b58853a2737c53ad7c3207bc7b6e0e2ff4f006167faa357250e9d811'


def inventory(site):
    return {p.relative_to(site).as_posix(): digest(p.read_bytes())
            for p in sorted(site.rglob('*')) if p.is_file()}


class ReturnLinks(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.code = False
        self.anchor = None
        self.links = []
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == 'code': self.code = True
        if tag == 'a': self.anchor = (attrs, self.code, [])

    def handle_data(self, data):
        if self.anchor: self.anchor[2].append(data)

    def handle_endtag(self, tag):
        if tag == 'code': self.code = False
        if tag == 'a' and self.anchor:
            attrs, in_code, text = self.anchor
            if ''.join(text) == LABEL: self.links.append((attrs, in_code))
            self.anchor = None


def authority(root, pristine, pin, pin_sha):
    """An independent oracle: original bytes, native headings/index, Ada unit declarations."""
    raw = (root/pin).read_bytes()
    require(digest(raw) == pin_sha, 'wrong reviewed source/native pin')
    evidence = json.loads(raw)
    require(inventory(pristine) == evidence['files'], 'wrong pristine native inventory')
    index = (pristine/'api/index.html').read_text().split('<h2 id=tagged-types>', 1)[0]
    packages = {}
    for filename in evidence['files'].keys() - {'api/index.html', 'api/gnatdoc.css'}:
        heads = re.findall(r'<h1>([\w.]+)</h1>', (pristine/filename).read_text())
        require(len(heads) == 1 and heads[0].lower() not in packages,
                'nonunique pristine package heading')
        path = PurePosixPath(filename).name
        require(len(re.findall(r'<a href=(?:"'+re.escape(path)+r'"|'+re.escape(path)+
                               r') target=document-content>'+re.escape(heads[0])+r'</a>', index)) == 1,
                'pristine package missing from native index')
        packages[heads[0].lower()] = (heads[0], filename)
    expected = {}
    for kind in ('sources', 'bodies'):
        seen = set()
        for name, entry in evidence.get(kind, {}).items():
            original = (root/name).read_bytes()
            require(digest(original) == (entry if kind == 'sources' and evidence['schema_version'] == 1
                                         else entry['sha256']), 'source differs from reviewed pin: '+name)
            # The pin admits only supported library units. Take the first
            # package header, rather than a name guessed from a basename.
            header = re.search(r'(?im)^\s*package\s+' + (r'body\s+' if kind == 'bodies' else '') +
                               r'([\w.]+)\s+(?:is\b|renames\b|with\b)', original.decode())
            require(header is not None, 'cannot locate independent unit header: '+name)
            key = header[1].lower()
            require(key in packages and key not in seen and
                    (isinstance(entry, str) or entry['package'].lower() == key),
                    'unauthorized or ambiguous source owner: '+name)
            seen.add(key)
            label, api = packages[key]
            page = 'api/source/'+name+'.html'
            expected[page] = dict(package=label, api=api, source=name, kind=kind,
                                  href='../'*(len(PurePosixPath(page).parts)-2)+PurePosixPath(api).name)
        require(kind != 'sources' or seen == set(packages), 'incomplete independent specification inventory')
    return expected


def coverage(site, root, expected):
    require({n for n in inventory(site) if n.startswith('api/source/')} == set(expected),
            'source page inventory differs from reviewed pin')
    counts = dict(specification_pages=0, body_pages=0, total_source_pages=len(expected),
                  verified_backlinks=0, missing_backlinks=0, invalid_backlinks=0)
    for page, record in expected.items():
        counts['body_pages' if record['kind'] == 'bodies' else 'specification_pages'] += 1
        value = (site/page).read_text()
        text = SourceText(value)
        original = (root/record['source']).read_bytes()
        nlines = original.count(b'\n') + bool(original and not original.endswith(b'\n'))
        require(text.text.encode() == original and text.anchors == [f'L{i}' for i in range(1, nlines+1)],
                'source bytes or physical line anchors changed: '+page)
        links = ReturnLinks(value).links
        if not links:
            counts['missing_backlinks'] += 1
        elif links != [([('href', record['href'])], False)] or not (
                urljoin('/repository/prefix/'+page, record['href']) == '/repository/prefix/'+record['api'] and
                f'<h1>{record["package"]}</h1>' in (site/record['api']).read_text()):
            counts['invalid_backlinks'] += 1
        else:
            counts['verified_backlinks'] += 1
    counts['backlink_coverage_percent'] = (100 * counts['verified_backlinks'] / len(expected)
                                           if expected else None)
    return counts


def compare(baseline, candidate, expected):
    """Require one exact insertion per independently identified source page, nothing else."""
    old, new = inventory(baseline), inventory(candidate)
    require(old.keys() == new.keys(), 'return link changed publication inventory')
    allowed = {MANIFEST, *expected} if expected else set()
    require({n for n in old if old[n] != new[n]} == allowed, 'unexpected return-link file delta')
    if expected:
        manifest = json.loads((baseline/MANIFEST).read_bytes())
        for name, record in expected.items():
            raw = (baseline/name).read_bytes()
            boundary = b'</samp></p>'
            require(raw.count(boundary) == 1, 'ambiguous source header boundary: '+name)
            insertion = f'<p><a href="{record["href"]}">{LABEL}</a></p>'.encode()
            wanted = raw.replace(boundary, boundary+insertion, 1)
            require((candidate/name).read_bytes() == wanted, 'unverified return-link delta: '+name)
            manifest['output_sha256'][name] = digest(wanted)
        require((candidate/MANIFEST).read_bytes() == sorted_json(manifest).encode(),
                'unexpected return-link manifest delta')
    return dict(changed=sorted(allowed), baseline_sha256=old, candidate_sha256=new)


def browser(site, expected, output):
    """Exercise first-class Chromium navigation on the actual publication, offline.

    Route every request to the local static tree (no server or service worker).
    The same bytes are mounted at / and at a multi-segment Pages-style prefix.
    """
    import mimetypes
    from urllib.parse import urlsplit

    from playwright.sync_api import expect, sync_playwright

    specs = {r['package']: (p, r) for p, r in expected.items() if r['kind'] == 'sources'}
    bodies = {r['package']: (p, r) for p, r in expected.items() if r['kind'] == 'bodies'}
    journeys, failures = [], []
    origin = 'http://127.0.0.1'
    with sync_playwright() as runner:
        launch = {'executable_path': os.environ['CHROMIUM_PATH']} if os.environ.get('CHROMIUM_PATH') else {}
        chrome = runner.chromium.launch(**launch)
        for prefix in ('/', '/pages/repository/'):
            for width, theme, js in ((1280, 'light', True), (390, 'dark', False)):
                base = origin + prefix
                context = chrome.new_context(viewport={'width': width, 'height': 800},
                                             color_scheme=theme, java_script_enabled=js,
                                             offline=True, service_workers='block')

                def serve(route):
                    url = urlsplit(route.request.url)
                    relative = url.path.removeprefix(prefix)
                    target = (site/relative).resolve()
                    if (url.netloc != '127.0.0.1' or url.scheme != 'http' or
                            not url.path.startswith(prefix) or
                            not target.is_relative_to(site.resolve()) or not target.is_file()):
                        failures.append(route.request.url)
                        route.abort()
                    else:
                        route.fulfill(path=target, content_type=mimetypes.guess_type(target.name)[0])

                context.route('**/*', serve)
                page = context.new_page()
                page.on('pageerror', lambda e: failures.append(str(e)))
                page.on('console', lambda msg: failures.append(msg.text) if msg.type == 'error' else None)
                page.on('requestfailed', lambda req: failures.append(req.url + ': ' + str(req.failure)))
                page.on('response', lambda res: failures.append(res.url) if res.status >= 400 else None)

                def returned(record, *, keyboard=False):
                    link = page.get_by_role('link', name=LABEL, exact=True)
                    expect(link).to_be_visible()
                    expect(link).to_have_attribute('href', record['href'])
                    if keyboard:
                        page.keyboard.press('Tab')
                        expect(link).to_be_focused()
                        page.keyboard.press('Enter')
                    else:
                        link.click()
                    page.wait_for_url(base+record['api'])
                    expect(page.get_by_role('heading', level=1, name=record['package'], exact=True)).to_be_visible()

                def direct(source, record):
                    page.goto(base+source)
                    returned(record, keyboard=True)
                    page.goto(base+source+'#L1')
                    expect(page.locator(':target')).to_have_attribute('id', 'L1')
                    expect(page.locator('body')).to_have_class('source-view')
                    require(page.locator('body').evaluate('e=>e.scrollWidth <= innerWidth+2'),
                            'source return layout overflows viewport')
                    returned(record)

                # Include a package with a body if present and a bodyless package
                # when one exists. All owners are separately audited statically.
                owners = [next(iter(bodies or specs))]
                bodyless = next((n for n in specs if n not in bodies and n not in owners), None)
                if bodyless: owners.append(bodyless)
                for owner in owners:
                    source, record = specs[owner]
                    direct(source, record)
                    page.goto(base+record['api'])
                    heading = page.get_by_role('heading', level=1, name=owner, exact=True)
                    spec_link = heading.locator('xpath=following-sibling::a[1]')
                    spec_link.click()
                    spec_url = page.url
                    require(spec_url.startswith(base+source+'#L'), 'API selected the wrong source specification')
                    returned(record)
                    page.go_back(); page.wait_for_url(spec_url)
                    expect(page.get_by_role('link', name=LABEL, exact=True)).to_be_visible()
                    page.go_forward(); page.wait_for_url(base+record['api'])
                    expect(heading).to_be_visible()
                    if owner in bodies:
                        body, body_record = bodies[owner]
                        direct(body, body_record)
                        heading.locator('xpath=following-sibling::a[2]').click()
                        require(page.url.startswith(base+body+'#L'), 'API selected the wrong source body')
                        returned(body_record)
                        spec_link.click()
                        page.get_by_role('navigation', name='Ada source correspondence').get_by_role(
                            'link', name='View body', exact=True).click()
                        require(page.url.startswith(base+body+'#L'), 'specification selected the wrong source body')
                        returned(body_record)
                    page.goto(base+source+'#L1')
                    page.screenshot(path=str(output.with_name(f'{output.stem}-{len(journeys)}.png')))
                    journeys.append(dict(prefix=prefix, width=width, theme=theme, javascript=js,
                                         package=owner, specification=source,
                                         body=bodies[owner][0] if owner in bodies else None,
                                         destination=record['api'], offline=True))
                context.close()
        version = chrome.version
        chrome.close()
    require(not failures, 'broken Chromium navigation or unexpected console error: '+repr(failures))
    result = dict(chromium=version, journeys=journeys, failures=failures)
    output.write_text(sorted_json(result))
    return result


def retained(repository, workspace, starting_main, official_python):
    """Rebuild retained, authenticated fixtures with each of the three engines."""
    from ada_gnatdoc_enhancer.pipeline import enhance, verify
    from pin_source_view import pin
    from qualify_body_navigation import BASELINE, commands_overlay

    require(subprocess.check_output(['git', '-C', str(starting_main), 'rev-parse', 'HEAD', 'HEAD^{tree}'])
            .decode().splitlines() == [START, START_TREE], 'wrong starting main identity')
    require(not subprocess.check_output(['git', '-C', str(starting_main), 'status', '--porcelain']),
            'dirty starting main')
    env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONNOUSERSITE': '1'}
    env.pop('PYTHONPATH', None)
    fixture_base = repository/'tests/real-fixtures'
    body_base = fixture_base/'body-navigation'
    provenance = json.loads((body_base/'provenance.json').read_bytes())
    results = {}
    for name in ('core', 'mel', 'commands'):
        kind = 'mel' if name == 'commands' else name
        fixture = fixture_base/('search-'+kind)
        for path, sha in json.loads((fixture/'provenance.json').read_bytes())['files'].items():
            require(digest((fixture/path).read_bytes()) == sha, 'retained fixture hash mismatch: '+path)
        work = workspace/name
        root, pristine = work/'authority', work/'pristine'
        shutil.copytree(fixture/'authority', root)
        shutil.copytree(fixture/'pristine', pristine)
        for path, sha in provenance[kind]['source_files'].items():
            raw = (body_base/kind/'authority'/path).read_bytes()
            require(digest(raw) == sha, 'retained body hash mismatch: '+path)
            (root/path).write_bytes(raw)
        if name == 'commands': commands_overlay(body_base, root, pristine, provenance[name])
        filename = BASELINE[kind]
        results[name] = {}
        for schema, highlighted in ((0, True), (1, False), (1, True), (2, True)):
            label = f'{schema}-'+('highlighted' if highlighted else 'plain')
            options, expected = {}, {}
            if schema:
                native_pin = root/f'pin-{schema}.json'
                if not native_pin.exists(): pin(root, filename, pristine, native_pin, schema)
                sha = digest(native_pin.read_bytes())
                options = dict(schema_version=schema, native_manifest=native_pin.name,
                               native_manifest_sha256=sha, mode='public-specifications'+
                               ('-and-bodies' if schema == 2 else ''))
                expected = authority(root, pristine, native_pin.name, sha)
            config = replace(load(root, filename), source_view=options, search=True,
                             resizable_sidebar=True, highlight=highlighted)
            official, baseline, candidate, rebuilt = (work/f'{k}-{label}' for k in
                                                       ('official', 'main', 'candidate', 'rebuilt'))
            for site in (official, baseline, candidate, rebuilt): shutil.copytree(pristine, site)
            code = ('from pathlib import Path\nfrom dataclasses import replace\n'
                    'from ada_gnatdoc_enhancer.config import load\n'
                    'from ada_gnatdoc_enhancer.pipeline import enhance, verify\n'
                    f'config = replace(load(Path({str(root)!r}), {filename!r}), source_view={options!r}, '
                    f'search=True, resizable_sidebar=True, highlight={highlighted!r})\n')
            wheel_check = (
                'import importlib.metadata as md, json\n'
                'from ada_gnatdoc_enhancer import __file__ as module\n'
                'from pathlib import Path\n'
                'd = md.distribution("ada-gnatdoc-enhancer")\n'
                'origin = json.loads(d.read_text("direct_url.json"))\n'
                f'if d.version != "0.1.9" or origin.get("archive_info", {{}}).get("hashes", {{}}).get("sha256") != {WHEEL!r} or '
                'Path(module).resolve() != Path(d.locate_file("ada_gnatdoc_enhancer/__init__.py")).resolve():\n'
                '    raise ValueError("wrong official v0.1.9 wheel")\n')
            for python, site, check, variables in (
                    (official_python, official, wheel_check, env),
                    (sys.executable, baseline, '', env | {'PYTHONPATH': str(starting_main/'src')})):
                subprocess.run([str(python), '-s', '-c', check+code+
                                f'p = Path({str(site)!r}); enhance(config, p); verify(config, p)'],
                               cwd=work, env=variables, check=True)
            for site in (candidate, rebuilt): enhance(config, site); verify(config, site)
            initial = inventory(candidate)
            require(enhance(config, candidate)['mode'] == 'verified' and
                    initial == inventory(candidate) == inventory(rebuilt), 'return publication not deterministic')
            results[name][label] = dict(
                comparison=compare(baseline, candidate, expected),
                official_sha256=inventory(official), official=coverage(official, root, expected),
                baseline=coverage(baseline, root, expected), candidate=coverage(candidate, root, expected))
            require(results[name][label]['candidate']['verified_backlinks'] == len(expected),
                    'incomplete verified backlink coverage')
            if schema and highlighted:
                browser(candidate, expected, work/f'browser-{label}.json')
    (workspace/'publication.json').write_text(sorted_json(results))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'pristine', 'baseline', 'candidate'):
        parser.add_argument('--'+name, type=Path)
    parser.add_argument('--config')
    parser.add_argument('--official', type=Path)
    parser.add_argument('--browser', type=Path, help='run Chromium and write the browser report here')
    parser.add_argument('--retained', type=Path, help='qualify the retained Core, MEL and Scheduling fixtures here')
    parser.add_argument('--starting-main', type=Path)
    parser.add_argument('--official-python', type=Path)
    args = parser.parse_args()
    if args.retained:
        if args.starting_main is None or args.official_python is None:
            parser.error('--retained requires --starting-main and --official-python')
        args.retained.mkdir(parents=True)
        retained(Path(__file__).resolve().parents[1], args.retained.resolve(),
                 args.starting_main.resolve(), args.official_python.absolute())
        return
    if not all((args.root, args.config, args.pristine, args.baseline, args.candidate)):
        parser.error('provide --retained or all of --root, --config, --pristine, --baseline and --candidate')
    options = load(args.root, args.config).source_view
    expected = authority(args.root, args.pristine, options['native_manifest'],
                         options['native_manifest_sha256']) if options else {}
    result = dict(baseline=coverage(args.baseline, args.root, expected),
                  candidate=coverage(args.candidate, args.root, expected),
                  comparison=compare(args.baseline, args.candidate, expected))
    require(result['candidate']['verified_backlinks'] == len(expected), 'incomplete verified backlink coverage')
    if args.official:
        result['official'] = coverage(args.official, args.root, expected)
        result['official_sha256'] = inventory(args.official)
    if args.browser:
        require(expected, 'browser qualification requires enabled source browsing')
        result['browser'] = browser(args.candidate, expected, args.browser)
    print(sorted_json(result), end='')


if __name__ == '__main__':
    main()