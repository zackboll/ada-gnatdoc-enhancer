#!/usr/bin/env python3
"""Run the OpenCL nested-package browser qualification at its hosted URL prefix."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import tempfile
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from ada_gnatdoc_enhancer.util import require, sorted_json


OWNERS = ('OpenCL.Results.Scalars', 'OpenCL.Results.Sequences')
LINES = {OWNERS[0]: {'package': 48, 'Result': 52, 'Failed': 64},
         OWNERS[1]: {'package': 90, 'Result': 95, 'Failed': 108}}


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def run(site, root, evidence):
    from playwright.sync_api import expect, sync_playwright

    evidence.mkdir(parents=True, exist_ok=False)
    index = json.loads((site/'api/gnatdoc-search-index.json').read_bytes())['records']
    destinations = {r['name']: r['href'] for r in index
                    if r['name'] in {*OWNERS, *(p + '.' + n for p in OWNERS for n in ('Result', 'Failed'))}}
    require(len(destinations) == 6, 'missing nested search destinations')
    source = (root/'src/opencl-results.ads').read_text().splitlines()
    report = dict(views=[], external_requests=[], errors=[], destinations=destinations)
    with tempfile.TemporaryDirectory(prefix='opencl-browser-') as tmp, ThreadingHTTPServer(
            ('127.0.0.1', 0), partial(Quiet, directory=tmp)) as server:
        shutil.copytree(site, Path(tmp)/'opencl_ada')
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        origin = f'http://127.0.0.1:{server.server_port}'
        prefix = origin + '/opencl_ada/api/'
        shell = prefix + 'index.html'
        source_url = prefix + 'source/src/opencl-results.ads.html'
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'))
                report['chromium'] = browser.version
                for width in (1280, 390):
                    for theme in ('light', 'dark'):
                        view = dict(width=width, theme=theme, checks=[], screenshots=[])
                        report['views'].append(view)
                        context = browser.new_context(viewport={'width': width, 'height': 850}, color_scheme=theme)
                        def local_only(route):
                            url = route.request.url
                            if url.startswith(origin + '/opencl_ada/'):
                                route.continue_()
                            else:
                                report['external_requests'].append(url)
                                route.abort()
                        context.route('**/*', local_only)
                        page = context.new_page()
                        page.on('pageerror', lambda error: report['errors'].append(str(error)))
                        frame = page.frame_locator('iframe[name=document-content]')
                        box = page.locator('#package-search')

                        def at(owner, declaration=None):
                            expect(frame.locator('h1')).to_have_text(owner)
                            expected = destinations[owner + '.' + declaration] if declaration else destinations[owner]
                            filename, _, anchor = expected.partition('#')
                            page.wait_for_function('(expected) => document.querySelector("iframe").contentWindow.location.href === expected',
                                                   arg=prefix+expected)
                            frame_url = page.frame(name='document-content').url
                            require(frame_url == prefix + expected, 'wrong nested iframe route: ' + frame_url)
                            params = parse_qs(urlsplit(page.url).query)
                            require(params.get('package') == [owner] and
                                    params.get('declaration', []) == ([anchor] if anchor else []),
                                    'wrong canonical nested route: ' + page.url)
                            if declaration:
                                expect(frame.locator(f'h4[id="{anchor}"]')).to_have_text(declaration)
                            view['checks'].append(dict(page=filename, owner=owner, declaration=declaration, anchor=anchor))

                        def screen(label):
                            name = f'{width}-{theme}-{label}.png'
                            page.screenshot(path=str(evidence/name), animations='disabled')
                            view['screenshots'].append(name)

                        def from_api(owner, term):
                            line = LINES[owner][term]
                            if term == 'package':
                                heading = frame.locator('h1')
                            else:
                                anchor = destinations[owner + '.' + term].partition('#')[2]
                                heading = frame.locator(f'h4[id="{anchor}"]')
                            heading.locator('xpath=following-sibling::a[1]').click()
                            page.wait_for_url(source_url + f'#L{line}')
                            actual = page.locator(f'#L{line}').text_content()
                            require(actual.rstrip('\n') == source[line-1], f'incorrect source anchor: {owner}.{term}')
                            view['checks'].append(dict(source_line=line, owner=owner, declaration=term))

                        page.goto(shell)
                        expect(page.locator('#package-results')).to_contain_text('Search public')
                        for owner in OWNERS:
                            page.get_by_role('link', name=owner, exact=True).click()
                            at(owner)
                            screen(owner.rsplit('.', 1)[1].lower())
                        page.go_back(); at(OWNERS[0])
                        page.go_forward(); at(OWNERS[1])

                        for term in ('Result', 'Failed'):
                            box.fill(term)
                            for owner in OWNERS:
                                qualified = owner + '.' + term
                                result = page.locator('#documentation-search-results').get_by_role(
                                    'link', name=qualified, exact=True)
                                expect(result).to_be_visible()
                                result.click(); at(owner, term)
                                box.fill(term)
                            if term == 'Result':
                                screen('unqualified-search')
                            for owner in OWNERS:
                                qualified = owner + '.' + term
                                box.fill(qualified)
                                result = page.locator('#documentation-search-results').get_by_role(
                                    'link', name=qualified, exact=True)
                                direct = result.get_attribute('href')
                                result.click(); at(owner, term)
                                page.goto(direct); at(owner, term)
                                from_api(owner, term)
                                page.go_back(); at(owner, term)

                        # Cache just the complete source specification and its
                        # stylesheet; prove browsing it requires no remote or
                        # same-origin network requests after acquisition.
                        page.goto(shell)
                        page.get_by_role('link', name=OWNERS[1], exact=True).click(); at(OWNERS[1])
                        from_api(OWNERS[1], 'package'); screen('exact-source')
                        css_url = prefix + 'gnatdoc-source.css'
                        assets = {source_url: ('text/html', (site/'api/source/src/opencl-results.ads.html').read_bytes()),
                                  css_url: ('text/css', (site/'api/gnatdoc-source.css').read_bytes())}
                        context.unroute('**/*')
                        offline_requests = []
                        def offline(route):
                            url = route.request.url.split('#', 1)[0]
                            offline_requests.append(url.replace(origin, ''))
                            if url in assets:
                                mime, body = assets[url]
                                route.fulfill(content_type=mime, body=body)
                            else:
                                route.abort()
                        context.route('**/*', offline)
                        context.set_offline(True)
                        page.reload()
                        expect(page.locator('#L90')).to_contain_text('package Sequences is')
                        page.get_by_role('link', name=OWNERS[0], exact=True).click()
                        page.wait_for_url(source_url + '#L48')
                        expect(page.locator('#L48')).to_contain_text('package Scalars is')
                        view['offline_assets'] = offline_requests
                        context.close()

                context = browser.new_context(java_script_enabled=False)
                page = context.new_page(); page.goto(shell)
                native = []
                for owner in OWNERS:
                    page.get_by_role('link', name=owner, exact=True).click()
                    frame = page.frame_locator('iframe[name=document-content]')
                    expect(frame.locator('h1')).to_have_text(owner)
                    require(page.frame(name='document-content').url == prefix + destinations[owner],
                            'incorrect JS-disabled native destination')
                    frame.locator('h1').locator('xpath=following-sibling::a[1]').click()
                    line = LINES[owner]['package']
                    page.wait_for_url(source_url + f'#L{line}')
                    expect(page.locator(f'#L{line}')).to_have_text(source[line-1].strip())
                    native.append(dict(owner=owner, source_line=line))
                    page.goto(shell)
                report['without_javascript'] = native
                context.close()
                browser.close()
        finally:
            server.shutdown()
            thread.join()
            (evidence/'browser.json').write_text(sorted_json(report))
    require(not report['external_requests'] and not report['errors'], 'unexpected browser requests or errors')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', required=True, type=Path)
    parser.add_argument('--source-root', required=True, type=Path)
    parser.add_argument('--evidence', required=True, type=Path)
    args = parser.parse_args()
    run(args.site, args.source_root, args.evidence)