#!/usr/bin/env python3
"""Follow every source link of an enhanced schema-2 site in Chromium.

For each public declaration: the native heading offers one specification link,
and one body link exactly if the manifest has a body line; each link opens the
line whose text equals that line of the source file; the operation lists of
the specification and body pages lead to each other; and search finds each
type and subprogram. Native pages are visited with and without JavaScript. For a
subprogram the opened line must also declare that name.

Which overload a body line belongs to is decided by GNAT, not here: see
`check_body_links_with_gnat.py`. The site and the sources are only read.
"""
from __future__ import annotations

import argparse
import functools
import json
import re
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TARGET = '''() => {
    const t = document.querySelector(':target');
    if (!t) return null;
    const r = t.getBoundingClientRect();
    return {id: t.id, text: t.textContent, visible: r.bottom > 0 && r.top < innerHeight};
}'''
LINKS = '''(id) => {
    const h = document.getElementById(id), found = [];
    for (let n = h && h.nextElementSibling; n && n.matches('a.view-source'); n = n.nextElementSibling)
        found.push([n.textContent, n.getAttribute('href')]);
    return {heading: h && h.textContent, links: found};
}'''


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def run(root: Path, site: Path) -> dict:
    from playwright.sync_api import sync_playwright
    data = json.loads((site / 'api/presentation.json').read_text(encoding='utf-8'))
    view = data['source_view']
    native = {re.search('<h1>([^<]+)</h1>', page)[1]: name for name, page in data['original_api_html'].items()
              if '<h1>' in page}
    body_page = {item['source']: item['page'] for item in view['bodies']}
    report = {'declarations': 0, 'specification_links': 0, 'body_links': 0, 'reciprocal_links': 0,
              'searches': 0, 'checks': 0, 'failures': []}
    sources = {}
    server = ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    origin = f'http://127.0.0.1:{server.server_port}/'

    def check(label, ok, **detail):
        report['checks'] += 1
        if not ok:
            report['failures'].append({'check': label, **detail})
        return bool(ok)

    def line(source, number):
        if source not in sources:
            sources[source] = (root / source).read_text(encoding='utf-8').split('\n')
        return sources[source][number-1]

    def at(page, label, url, source, number, entry, where):
        """The page must show this source line, for a subprogram its declaration."""
        state = page.evaluate(TARGET)
        text = line(source, number)
        name = entry['name'].rpartition('.')[2]
        check(label, page.url == origin + url + f'#L{number}' and state is not None and state['id'] == f'L{number}' and
              state['text'].removesuffix('\n') == text and state['visible'] and
              (entry['kind'] not in ('function', 'procedure') or
               re.search(rf"\b{entry['kind']}\s+{re.escape(name)}(?!\w)", text, re.I) is not None),
              url=page.url, state=state, source_text=text, **where)

    def follow(page, label, link, *expected):
        if check('one link: ' + label, link.count() == 1, count=link.count(), **expected[-1]):
            link.click()
            page.wait_for_load_state()
            at(page, label, *expected)
            return True
        return False

    def row(page, entry, number, text):
        """The link of one operation in a source page's correspondence list."""
        page.locator('nav details').evaluate('(e) => { e.open = true; }')
        item = page.locator('nav li').filter(has=page.get_by_role(
            'link', name=f"{entry['name']} (line {number})", exact=True))
        return item.get_by_role('link', name=text, exact=True)

    def visit(page, unit, entry, javascript):
        where = {'name': entry['name'], 'line': entry['line'], 'javascript': javascript}
        spec = unit['page'], unit['source'], entry['line'], entry, where
        expected = [['View specification', f"{unit['page'].removeprefix('api/')}#L{entry['line']}"]]
        if 'body_line' in entry:
            body = body_page[entry['body_source']], entry['body_source'], entry['body_line'], entry, where
            expected.append(['View body', f"{body[0].removeprefix('api/')}#L{entry['body_line']}"])
        home = f"{origin}{native[unit['package']]}#{entry['anchor']}"
        page.goto(home)
        state = page.evaluate(LINKS, entry['anchor'])
        check('native heading and its links', state == {'heading': entry['name'].rpartition('.')[2], 'links': expected},
              state=state, expected=expected, **where)
        beside = page.locator(f"h4[id='{entry['anchor']}']")
        report['specification_links'] += follow(page, 'specification link', beside.locator('xpath=following-sibling::a[1]'), *spec)
        if 'body_line' not in entry:
            return
        report['reciprocal_links'] += follow(page, 'specification page to body', row(
            page, entry, entry['line'], f"View body at line {entry['body_line']}"), *body)
        report['reciprocal_links'] += follow(page, 'body page to specification', row(
            page, entry, entry['body_line'], f"View specification at line {entry['line']}"), *spec)
        page.goto(home)
        report['body_links'] += follow(page, 'body link', beside.locator('xpath=following-sibling::a[2]'), *body)

    def search(page, unit, entry):
        where = {'name': entry['name'], 'line': entry['line']}
        page.goto(origin + 'api/index.html')
        page.wait_for_function("document.getElementById('package-results').textContent.startsWith('Search public')")
        page.locator('#package-search').fill(entry['name'])
        found = page.locator(f"#documentation-search-results a[href$='declaration={entry['anchor']}']")
        if check('search offers the declaration', found.count() == 1, count=found.count(), **where):
            found.click()
            heading = page.frame_locator('iframe[name=document-content]').locator(f"h4[id='{entry['anchor']}']")
            heading.wait_for(state='visible')
            report['searches'] += check('search result opens the declaration', heading.evaluate(
                '(e) => e.matches(":target") && e.getBoundingClientRect().top < innerHeight'), **where)

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            report['chromium'] = browser.version
            for javascript in (True, False):
                context = browser.new_context(java_script_enabled=javascript)
                problems = []
                context.on('request', lambda r: r.url.startswith((origin, 'data:'))
                           or problems.append('off-origin request: ' + r.url))
                page = context.new_page()
                page.on('pageerror', lambda e: problems.append('page error: ' + str(e)))
                page.on('console', lambda m: m.type == 'error' and problems.append('console: ' + m.text))
                page.on('response', lambda r: r.status >= 400 and problems.append(f'{r.status}: {r.url}'))
                for unit in view['files']:
                    for entry in unit['declarations']:
                        if entry['anchor'] is None:
                            continue
                        report['declarations'] += 1
                        visit(page, unit, entry, javascript)
                        # Constants are not indexed, see docs/documentation-search.md.
                        if javascript and entry['kind'] != 'constant' and (site / 'api/gnatdoc-search-index.json').is_file():
                            search(page, unit, entry)
                check('no page error or request problem', not problems, problems=problems[:5], javascript=javascript)
                context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    report['status'] = 'pass' if report['body_links'] and not report['failures'] else 'fail'
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--site', type=Path, required=True, help='enhanced schema-2 site (not modified)')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = run(args.source_root.resolve(), args.site.resolve())
    args.output.write_text(json.dumps(result, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k != 'failures'} | {'failures': len(result['failures'])}))
    raise SystemExit(0 if result['status'] == 'pass' else 2)
