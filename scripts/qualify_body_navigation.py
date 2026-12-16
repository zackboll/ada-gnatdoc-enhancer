#!/usr/bin/env python3
"""Frozen/released parity, authentic body reconstruction and Chromium gates."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import replace
import functools
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import posixpath
import re
import shutil
import subprocess
import sys
import threading

from ada_gnatdoc_enhancer import __version__
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.qualification import hashes, identities, preserve_native
from ada_gnatdoc_enhancer.util import digest, require, sorted_json
from pin_source_view import pin
from qualify_source_view import Quiet, SourceText, check_source_page
from compare_release_017_018 import compare as compare_release
from compare_release_018_019 import compare as compare_candidate
from qualify_release_017_018 import check_frozen as check_historical_frozen
from release_019_authorities import check_frozen, check_runtime, render


MANIFEST = 'api/presentation.json'
ANCHOR = r'<a class="view-source" target="_top" href="source/[A-Za-z0-9_.\-/]+\.{}\.html#L[1-9][0-9]*">{}</a>'
BASELINE = {'mel': 'docs/gnatdoc-enhance.toml', 'core': 'default.toml'}


def baseline(start, root, filename, site, options, *, official=None, historical=False):
    code = ('from pathlib import Path; from dataclasses import replace; '
            'from ada_gnatdoc_enhancer.config import load; '
            'from ada_gnatdoc_enhancer.pipeline import enhance, verify; '
            f'c=replace(load(Path({str(root)!r}), {filename!r}), source_view={options!r}, '
            'search=True, resizable_sidebar=True); '
            f'p=Path({str(site)!r}); enhance(c,p); verify(c,p)')
    if historical:
        check = ('from pathlib import Path\nfrom ada_gnatdoc_enhancer import __version__, __file__\n'
                 f'if __version__ != "0.1.7" or Path(__file__).resolve() != Path({str(start/"src/ada_gnatdoc_enhancer/__init__.py")!r}):\n'
                 '    raise ValueError("wrong historical frozen engine")\n')
        subprocess.run([sys.executable, '-s', '-c', check+code], cwd=site.parent, check=True,
                       env={**os.environ, 'PYTHONPATH': str(start/'src'), 'PYTHONDONTWRITEBYTECODE': '1'})
    else:
        render('\n'+code, site.parent, official=official, frozen=start if official is None else None)


def compare(schema1, schema2):
    """Byte-compare unchanged content; classify only the body/navigation delta."""
    old, new = hashes(schema1), hashes(schema2)
    first = json.loads((schema1/MANIFEST).read_bytes()); second = json.loads((schema2/MANIFEST).read_bytes())
    identity = second['source_view']; spec_pages = {f['page'] for f in identity['files']}
    bodies = {f['page'] for f in identity['bodies']}
    native = set(first['original_api_html']) - {'api/index.html'}
    require(set(new) == set(old) | bodies and not set(old) & bodies, 'body-mode inventory delta')
    for name in old:
        if name in native:
            rendered = (schema2/name).read_text()
            rendered = re.sub(' ' + ANCHOR.format('adb', 'View body'), '', rendered)
            rendered = re.sub('(' + ANCHOR.format('ads', 'View specification') + ')',
                              lambda m: m[0].replace('>View specification</a>', '>View source</a>'), rendered)
            require(rendered.encode() == (schema1/name).read_bytes(), 'unclassified API delta: ' + name)
        elif name in spec_pages:
            rendered = re.sub(rb'<nav aria-label="Ada source correspondence">.*?</nav>', b'',
                              (schema2/name).read_bytes())
            require(rendered == (schema1/name).read_bytes(), 'unclassified specification delta: ' + name)
        elif name != MANIFEST:
            require(old[name] == new[name], 'unrelated body-mode publication delta: ' + name)
    records = [{**f, 'declarations': [{k: v for k, v in e.items() if k not in
               ('body_source', 'body_line', 'body_omission')} for e in f['declarations']]}
               for f in identity['files']]
    require(records == first['source_view']['files'], 'specification inventory changed')
    keys = ('body_pages', 'body_operation_links', 'body_operation_omissions')
    current_counts = {k: v for k, v in second['counts'].items() if k not in keys}
    current_counts.update({k: first['counts'][k] for k in ('files', 'html_pages', 'links') if k in first['counts']})
    require(current_counts == first['counts'], 'unrelated presentation counts changed')
    require(second['output_sha256'] == {n: new[n] for n in set(first['output_sha256']) | bodies},
            'body-mode output hashes differ from complete inventory')
    for key in set(first) | set(second):
        if key not in ('source_view', 'output_sha256', 'counts'):
            require(first[key] == second[key], 'unclassified presentation metadata: ' + key)
    return dict(added=sorted(bodies), changed=sorted(n for n in old if old[n] != new[n]),
                schema1_sha256=old, schema2_sha256=new)


def commands_overlay(fixtures, root, site, provenance):
    for kind, dest, key in (('authority', root, 'source_files'), ('pristine', site, 'native_files')):
        for path, sha in provenance[key].items():
            data = (fixtures/'commands'/kind/path).read_bytes()
            require(digest(data) == sha, 'Commands acquisition fingerprint mismatch')
            (dest/path).write_bytes(data)


def prepare(repository, start, historical, workspace, official):
    check_frozen(start)
    check_historical_frozen(historical)
    check_runtime(start, repository)
    require(__version__ == '0.1.9', 'wrong body-navigation candidate version')
    fixtures = repository/'tests/real-fixtures'; body_fixtures = fixtures/'body-navigation'
    provenance = json.loads((body_fixtures/'provenance.json').read_bytes()); results = {}
    completions = json.loads((body_fixtures/'expression-destinations.json').read_bytes())
    for name in ('mel', 'core', 'commands'):
        print('Qualifying schema 2:', name, flush=True)
        kind = 'mel' if name == 'commands' else name
        fixture = fixtures/('search-'+kind); filename = BASELINE[kind]
        for path, sha in json.loads((fixture/'provenance.json').read_bytes())['files'].items():
            require(digest((fixture/path).read_bytes()) == sha, 'baseline fixture fingerprint mismatch')
        root = workspace/(name+'-authority'); shutil.copytree(fixture/'authority', root)
        pristine = workspace/(name+'-pristine'); shutil.copytree(fixture/'pristine', pristine)
        for path, sha in provenance[kind]['source_files'].items():
            raw = (body_fixtures/kind/'authority'/path).read_bytes()
            require(digest(raw) == sha, 'body acquisition fingerprint mismatch')
            (root/path).write_bytes(raw)
        if name == 'commands':
            commands_overlay(body_fixtures, root, pristine, provenance[name])
        config = replace(load(root, filename), search=True, resizable_sidebar=True)
        before = hashes(root)
        disabled = workspace/(name+'-disabled'); shutil.copytree(pristine, disabled)
        old = workspace/(name+'-start-disabled'); shutil.copytree(pristine, old)
        enhance(config, disabled); verify(config, disabled); baseline(start, root, filename, old, {})
        parity = {}; official_parity = {}; frozen_parity = {}; options = {}

        def compare_modes(frozen, candidate, mode, schema, destinations=None):
            released = workspace/f'{name}-official-{mode}'
            shutil.copytree(pristine, released)
            selected = options[schema] if schema else {}
            legacy = workspace/f'{name}-historical-{mode}'
            shutil.copytree(pristine, legacy)
            baseline(historical, root, filename, legacy, selected, historical=True)
            baseline(None, root, filename, released, selected, official=official)
            parity[mode] = compare_release(legacy, released, authority='frozen', schema=schema)
            official_parity[mode] = compare_candidate(released, candidate, authority='official',
                                                       schema=schema, destinations=destinations)
            frozen_parity[mode] = compare_candidate(frozen, candidate, authority='frozen', schema=schema)

        compare_modes(old, disabled, 'disabled', 0)
        for schema in (1, 2):
            filename_pin = f'source-native-{schema}.json'
            path = root/filename_pin
            pin(root, filename, pristine, path, schema)
            options[schema] = dict(schema_version=schema, native_manifest=filename_pin,
                                   native_manifest_sha256=digest(path.read_bytes()), mode=(
                'public-specifications' + ('-and-bodies' if schema == 2 else '')))
        schema1 = workspace/(name+'-schema1'); shutil.copytree(pristine, schema1)
        old1 = workspace/(name+'-start-schema1'); shutil.copytree(pristine, old1)
        baseline(start, root, filename, old1, options[1])
        settings = replace(config, source_view=options[1]); enhance(settings, schema1); verify(settings, schema1)
        compare_modes(old1, schema1, 'schema1', 1)
        settings = replace(config, source_view=options[2])
        site = workspace/name; shutil.copytree(pristine, site)
        counts = enhance(settings, site); verify(settings, site)
        old2 = workspace/(name+'-start-schema2'); shutil.copytree(pristine, old2)
        baseline(start, root, filename, old2, options[2])
        destinations = {}
        for spec, evidence in completions[name].items():
            for path, sha in evidence['sources'].items():
                require(digest((root/path).read_bytes()) == sha, 'expression oracle source identity: '+path)
            for spec_line, body_line in evidence['lines']:
                require((spec, spec_line) not in destinations, 'duplicate expression oracle line')
                destinations[spec, spec_line] = body_line
        compare_modes(old2, site, 'schema2', 2, destinations)
        initial = hashes(site); enhance(settings, site)
        repeat = workspace/(name+'-repeat'); shutil.copytree(pristine, repeat); enhance(settings, repeat)
        require(hashes(site) == hashes(repeat) == initial, 'schema-2 determinism/idempotence failure')
        require(before.items() <= hashes(root).items(), 'original source changed')
        data = json.loads((site/MANIFEST).read_bytes()); identity = data['source_view']
        totals = {'mel': (350, 578, 928), 'commands': (359, 580, 939), 'core': (200, 40, 240)}
        released_links = json.loads((workspace/f'{name}-official-schema2'/MANIFEST).read_bytes())['counts']['body_operation_links']
        require((released_links, len(destinations), counts['body_operation_links']) == totals[name],
                'retained expression/ordinary destination totals changed: '+name)
        require({n: digest(v.encode()) for n, v in data['original_api_html'].items()} ==
                {n: h for n, h in hashes(pristine).items() if n.endswith('.html')},
                'native HTML not preserved byte-for-byte')
        for record in identity['files'] + identity['bodies']:
            raw = (root/record['source']).read_bytes()
            parsed = SourceText((site/record['page']).read_text())
            require(parsed.text.encode() == raw and record['sha256'] == digest(raw) and
                    parsed.anchors == [f'L{i}' for i in range(1, record['lines']+1)],
                    'body-mode complete source/line fidelity failure')
        journeys = oracle(name, root, data)
        restored = preserve_native(identities(pristine), site, config=settings, pristine=pristine)
        omissions = Counter(e.get('body_omission') for f in identity['files'] for e in f['declarations']
                            if 'body_omission' in e)
        results[name] = dict(counts=counts, historical_frozen_017_to_official_018=parity,
                             official_018_parity=official_parity, frozen_feature_main_parity=frozen_parity,
                             ordinary_destinations=released_links,
                             expression_destinations=len(destinations),
                             comparison=compare(schema1, site), source_view=identity, journeys=journeys,
                             omissions=dict(omissions), native_preservation=restored,
                             deterministic=True, idempotent=True)
        print(name, counts, dict(omissions), flush=True)
    (workspace/'body-publication.json').write_text(sorted_json(results))
    return results


def oracle(name, root, data):
    """Independent full-header oracle for mandatory journeys; never uses the walker."""
    specs = {
        'mel': ('AMS.MEL.IR.Image', [
            ('Submit_Navigation_Report', r'function Submit_Navigation_Report\s+\(Object : AMS\.MEL\.IR\.Image_Stream; Report : Navigation_Report\) return Navigation_Request')]),
        'core': ('OpenCV.Core', [
            ('Create', r'function Create\s+\(Rows, Columns : Natural; Element_Type : Mat_Type\) return Mat'),
            ('Create', r'function Create\s+\(Shape : Dimension_Array; Element_Type : Mat_Type\) return Mat')]),
        'commands': ('AMS.MEL.IR.Scheduling.Commands', [
            ('Exec_Stare', r'function Exec_Stare\s*\(Channel : Scheduling_Channel; Value : Stare_Task\) return Stare_Request'),
            ('Wait', r'function Wait\s*\(Request : Abort_Request; Timeout_Milliseconds : Natural\) return Abort_Result')]),
    }
    owner, profiles = specs[name]; identity = data['source_view']
    expressions = {
        'commands': [('Wait', r'function Wait \(Request : Stare_Request; Timeout_Milliseconds : Natural\) return Stare_Result')],
        'core': [('Create', r'function Create \(Dimensions : Size; Element_Type : Mat_Type\) return Mat')],
    }.get(name, [])
    spec = next(f for f in identity['files'] if f['package'] == owner)
    body = next(f for f in identity['bodies'] if f['package'] == owner)
    api = next(n for n, html in data['original_api_html'].items() if '<h1>'+owner+'</h1>' in html)
    spec_text = (root/spec['source']).read_text(); body_text = (root/body['source']).read_text()
    def locate(text, pattern, end):
        found = list(re.finditer(r'(?m)^[ \t]*(' + pattern + r')(?=\s*' + end + ')', text))
        require(len(found) == 1, 'independent full header oracle not unique: ' + pattern)
        return text.count('\n', 0, found[0].start(1)) + 1, found[0][1]
    out = []
    pinned_lines = {'mel': [(775, 509)], 'commands': [(74, 46), (123, 162), (83, 76)]}
    for symbol, pattern in profiles + expressions:
        expression = (symbol, pattern) in expressions
        spec_line, _ = locate(spec_text, pattern, r'(?:;|with\s+Pre\b)')
        body_line, header = locate(body_text, pattern, r'is\s*\(' if expression else r'is\b(?!\s*\()')
        found = [e for e in spec['declarations'] if e['name'] == owner+'.'+symbol and e['line'] == spec_line]
        require(len(found) == 1 and found[0].get('body_line') == body_line and
                found[0].get('body_source') == body['source'], 'wrong oracle implementation destination: '+symbol)
        out.append(dict(api=api, package=owner, symbol=symbol, anchor=found[0]['anchor'], spec=spec['page'],
                        body=body['page'], spec_line=spec_line, body_line=body_line, profile=header,
                        expression=expression))
    if name in pinned_lines:
        require([(j['spec_line'], j['body_line']) for j in out] == pinned_lines[name],
                'independent source headers moved in the pinned fixture')
    else:
        require(len({j['body_line'] for j in out}) == len(out), 'overload body lines must be distinct')
    return out


def browser(workspace, results, *, strict_http=False, exact_tokens=False):
    from playwright.sync_api import expect, sync_playwright
    from restoration_ledger import Recorder, account
    server = ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(workspace)))
    thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
    origin = f'http://127.0.0.1:{server.server_port}/'
    checks, journeys, external, errors, http_errors = [], [], [], [], []
    token_checks, failed_requests, replaced_restorations, recorders = [], [], [], []
    try:
        with sync_playwright() as p:
            options = {'executable_path': os.environ['CHROMIUM_PATH']} if os.environ.get('CHROMIUM_PATH') else {}
            chromium = p.chromium.launch(headless=True, **options)
            version = chromium.version
            for width in (1280, 390):
                for theme in ('light', 'dark'):
                    for js in (True, False):
                        context = chromium.new_context(viewport=dict(width=width, height=900), service_workers='block',
                            color_scheme=theme, java_script_enabled=js,
                            permissions=['clipboard-read', 'clipboard-write'])
                        context.on('page', lambda page: page.on('pageerror', lambda err: errors.append(str(err))))
                        if strict_http:
                            context.on('response', lambda response: http_errors.append((response.status, response.url))
                                       if response.status >= 400 else None)
                        restoring = None
                        if exact_tokens:
                            def request_failed(request):
                                failure = (request.url, request.failure)
                                if (restoring is not None and request.url == restoring['url'] and
                                        request.resource_type == 'document' and request.failure == 'net::ERR_ABORTED'):
                                    restoring['aborted'].append((request, failure))
                                else:
                                    failed_requests.append(failure)

                            def request_finished(request):
                                if (restoring is not None and request.url == restoring['url'] and
                                        request.resource_type == 'document'):
                                    response = request.response()
                                    if response is not None and response.ok:
                                        restoring['completed'].append(request)

                            context.on('requestfailed', request_failed)
                            context.on('requestfinished', request_finished)
                        def offline(route):
                            url = route.request.url
                            relative = url.removeprefix(origin).partition('?')[0]
                            if url.startswith(origin) and (not exact_tokens or relative in allowed_requests):
                                route.continue_()
                            else:
                                external.append(route.request.url); route.abort()
                        context.route('**/*', offline)
                        page = context.new_page(); page.set_default_timeout(10000)
                        if exact_tokens:
                            # Observation only: raw CDP request/frame evidence for every Back action.
                            recorder = Recorder(context, page)
                            recorders.append(recorder)
                        for name, result in results.items():
                            base = origin+name+'/'
                            if exact_tokens:
                                allowed_requests = {name+'/'+p.relative_to(workspace/name).as_posix()
                                                    for p in (workspace/name).rglob('*') if p.is_file()}

                                def defining_token(j, side):
                                    line = j[side+'_line']
                                    column = j[side+'_column']
                                    records = result['source_view']['files' if side == 'spec' else 'bodies']
                                    record, = [r for r in records if r['page'] == j[side]]
                                    raw = (workspace/(name+'-authority')/record['source']).read_bytes().decode('utf-8')
                                    # The complete historical check below also drives Line 1;
                                    # do not change the active fragment during this journey.
                                    require(page.locator('pre.source-code code').text_content() == raw,
                                            'exact journey source text differs')
                                    target = page.locator(':target')
                                    expect(target).to_have_attribute('id', 'L'+str(line))
                                    raw_line = raw.splitlines()[line-1]
                                    actual = target.text_content().removesuffix('\n')
                                    require(actual == raw_line and re.match(re.escape(j['symbol'])+r'(?!\w)',
                                            actual[column-1:], re.I), 'wrong compiler defining token in Chromium')
                                    token_checks.append(dict(site=name, side=side, line=line, column=column,
                                                             symbol=j['symbol'], width=width, theme=theme, javascript=js))
                            def go(link, url):
                                # Start from the link and move focus using real
                                # keyboard input. In an iframe, focusing an
                                # element alone does not update input modality.
                                focused = False
                                link.focus()
                                for _ in range(2):
                                    page.keyboard.press('Tab')
                                    page.keyboard.press('Shift+Tab')
                                    if link.evaluate('(e)=>e === e.ownerDocument.activeElement && e.matches(\':focus-visible\')'):
                                        focused = True
                                        break
                                    link.focus()
                                require(focused, 'source link not keyboard-focus-visible: '+url)
                                require(link.evaluate('(e)=>getComputedStyle(e).outlineStyle') != 'none',
                                        'source navigation keyboard focus outline missing: '+url)
                                link.press('Enter'); page.wait_for_url(url)
                            for j in result['journeys']:
                                page.goto(base+j['api'])
                                heading = page.get_by_role('heading', name=j['package'], exact=True)
                                spec_link = heading.locator('xpath=following-sibling::a[1]')
                                expect(spec_link).to_have_text('View specification')
                                spec_package = base+'api/'+spec_link.get_attribute('href')
                                go(spec_link, spec_package)
                                expect(page.locator(':target')).to_contain_text('package '+j['package'])
                                package_body = page.get_by_role('link', name='View body', exact=True)
                                body_package = base+posixpath.join(posixpath.dirname(j['body']), package_body.get_attribute('href'))
                                go(package_body, body_package)
                                expect(page.locator(':target')).to_contain_text('package body '+j['package'])
                                go(page.get_by_role('link', name='View specification', exact=True), spec_package)
                                api = base+j['api']+'#'+j['anchor']
                                scope = page
                                searched = js and j['expression']
                                if searched:
                                    page.goto(base+'api/index.html')
                                    page.locator('#package-search').fill(j['package']+'.'+j['symbol'])
                                    result_link = page.locator(f'#documentation-search-results a[href$="declaration={j["anchor"]}"]')
                                    result_link.click()
                                    page.wait_for_url('**declaration='+j['anchor'])
                                    api = page.url
                                    scope = page.frame_locator('iframe[name="document-content"]')
                                else:
                                    page.goto(api)
                                if searched:
                                    expect(scope.locator(':target')).to_have_attribute('id', j['anchor'])
                                else:
                                    expect(page.locator(':target')).to_have_attribute('id', j['anchor'])
                                defining = scope.locator('[id="'+j['anchor']+'"]')
                                expect(defining).to_have_text(j['symbol'])
                                # Establish the right fragment (and iframe focus) before navigating.
                                expect(defining).to_be_visible()
                                native_body = defining.locator('xpath=following-sibling::a[2]')
                                expect(native_body).to_have_text('View body')
                                target = base+j['body']+'#L'+str(j['body_line'])
                                go(native_body, target)
                                expect(page.locator(':target')).to_have_attribute('id', 'L'+str(j['body_line']))
                                if exact_tokens:
                                    defining_token(j, 'body')
                                length = j['profile'].count('\n') + 1
                                actual = ''.join(page.locator(f'#L{i}').text_content() for i in
                                                 range(j['body_line'], j['body_line']+length))
                                require(actual.lstrip().startswith(j['profile']), 'browser wrong overload profile')
                                page.reload(); expect(page.locator(':target')).to_be_visible()
                                fresh = context.new_page(); fresh.goto(target)
                                expect(fresh.locator(':target')).to_have_attribute('id', 'L'+str(j['body_line'])); fresh.close()
                                if exact_tokens and searched:
                                    restoring = dict(url=base+j['api'], aborted=[], completed=[])
                                    recorder.begin(j, width, theme, js, restoring['url'], api)
                                page.go_back(); page.wait_for_url(api)
                                if restoring is not None:
                                    # Chromium's native history restoration and the router can
                                    # request the same iframe document. Retain a cancellation
                                    # separately only if its replacement finished successfully
                                    # and restored the exact expected native anchor before Forward.
                                    frame = page.frame(name='document-content')
                                    frame.wait_for_url(base+j['api']+'#'+j['anchor'], wait_until='load')
                                    expect(scope.locator(':target')).to_have_attribute('id', j['anchor'])
                                    cancelled = restoring['aborted']
                                    recorder.end(frame, cancelled, restoring['completed'], base+j['api']+'#'+j['anchor'])
                                    if len(cancelled) == 1 and any(
                                            r is not cancelled[0][0] and r.frame is frame for r in restoring['completed']):
                                        replaced_restorations.append(dict(url=restoring['url'], error=cancelled[0][1][1],
                                                                          anchor=j['anchor'], width=width, theme=theme,
                                                                          javascript=js))
                                    else:
                                        failed_requests.extend(failure for _, failure in cancelled)
                                    restoring = None
                                page.go_forward(); page.wait_for_url(target)
                                page.get_by_text('Corresponding operations', exact=True).click()
                                row = page.locator('nav li').filter(has=page.get_by_role('link', name=
                                    j['package']+'.'+j['symbol']+' (line '+str(j['body_line'])+')', exact=True))
                                destination = base+j['spec']+'#L'+str(j['spec_line'])
                                go(row.get_by_role('link', name='View specification at line '+str(j['spec_line'])), destination)
                                if exact_tokens:
                                    defining_token(j, 'spec')
                                page.get_by_text('Corresponding operations', exact=True).click()
                                row = page.locator('nav li').filter(has=page.get_by_role('link', name=
                                    j['package']+'.'+j['symbol']+' (line '+str(j['spec_line'])+')', exact=True))
                                go(row.get_by_role('link', name='View body at line '+str(j['body_line'])), target)
                                journeys.append(dict(site=name, width=width, theme=theme, javascript=js,
                                                     search=searched, **j))
                            # Check the whole body inventory in every browser configuration.
                            for record in result['source_view']['bodies']:
                                page.goto(base+record['page'])
                                raw = (workspace/(name+'-authority')/record['source']).read_bytes()
                                checks.append(dict(site=name, page=record['page'], width=width, theme=theme,
                                    javascript=js, **check_source_page(page, raw, record['lines'])))
                        context.close()
            chromium.close()
    finally:
        server.shutdown(); server.server_close(); thread.join(timeout=2)
    (workspace/'body-browser.json').write_text(sorted_json(dict(chromium=version, checks=checks, journeys=journeys,
                                                               external_requests=external, runtime_errors=errors,
                                                               **({'http_errors': http_errors} if strict_http else {}),
                                                                **(dict(token_checks=token_checks, failed_requests=failed_requests,
                                                                        replaced_restorations=replaced_restorations)
                                                                  if exact_tokens else {}))))
    if exact_tokens:
        # Retain every raw observation before classification so a rejection stays inspectable.
        pages = [r.record() for r in recorders]
        (workspace/'restoration-events.json').write_text(sorted_json(pages))
        ledger = account(pages, journeys, replaced_restorations)
        (workspace/'restoration-ledger.json').write_text(sorted_json(dict(ledger, chromium=version)))
    require(not external and not errors and not http_errors, 'body navigation offline/runtime failure')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--starting-main', type=Path)
    parser.add_argument('--historical-main', type=Path)
    parser.add_argument('--official-python', type=Path)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--browser', action='store_true')
    parser.add_argument('--browser-only', action='store_true')
    args = parser.parse_args()
    if args.browser_only:
        results = json.loads((args.workspace/'body-publication.json').read_bytes())
    else:
        require(all((args.starting_main, args.historical_main, args.official_python)),
                'both frozen main trees and official v0.1.8 wheel interpreter are required')
        args.workspace.mkdir(parents=True, exist_ok=False)
        results = prepare(args.repository, args.starting_main.resolve(), args.historical_main.resolve(), args.workspace.resolve(),
                          args.official_python.absolute())
    if args.browser or args.browser_only:
        browser(args.workspace, results)