#!/usr/bin/env python3
"""Chromium navigation check for source-verified declaration projections.

Takes an ALREADY enhanced and verified site and does not modify it. Rebuilds
every non-exact projection from the pinned native originals in the
presentation manifest and the configured sources, independently of the
publication step. For each projected declaration it clicks the page's own
summary link and requires that:

* the fragment target is exactly the projected heading and is scrolled into
  view (overloads land on their own sections);
* the rendered declaration text equals GNATdoc's native text, so no omitted
  indicator or completion is invented or lost by presentation;
* no page error, console error, failed request or off-origin request occurs.

Each page is also loaded with JavaScript disabled.

An enumeration accepted with lone comma lines omits literals, so the places
that show the complete source declaration are followed too, if the site has
them: its "View specification" link must reach the line that declares the
type, on a page that shows every omitted literal, and a search for each
omitted identifier must offer the declaration and open its heading.

This is a local Chromium
check, not a cross-browser or hosted-deployment certification. Playwright is
an optional test tool, not a runtime dependency.
"""
from __future__ import annotations

import argparse
import functools
import html
import json
import re
import tempfile
import threading
from collections import Counter
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.native_html import SECTION, snapshot
from ada_gnatdoc_enhancer.pipeline import MANIFEST


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def projections(root: Path, configuration: str, site: Path) -> list[dict]:
    """Non-exact projections of the pinned native pages, with native text."""
    config = load(root, configuration)
    originals = json.loads((site / MANIFEST).read_text(encoding='utf-8'))['original_api_html']
    with tempfile.TemporaryDirectory() as temp:
        raw = Path(temp)
        (raw / 'api').mkdir()
        for name, text in originals.items():
            (raw / name).write_text(text, encoding='utf-8')
        (raw / 'api/gnatdoc.css').write_bytes((site / 'api/gnatdoc.css').read_bytes())
        native = snapshot(config, raw)
    text = {}
    for name, page in originals.items():
        for match in SECTION.finditer(page):
            text[(Path(name).name, match[1] or match[2])] = html.unescape(match[4])
    return [dict(row, native=text[(row['page'], row['anchor'])]) for row in native.profile_matches]


def omitted_names(row: dict) -> list[str]:
    """Identifier literals GNATdoc omitted from a lone-comma enumeration."""
    return [t for t in row['omitted_source_tokens'] if t[0] != "'"] if 'renderer_lone_comma_lines' in row else []


def check_source(page, check, row: dict, where: dict) -> None:
    """Follow the projected heading's own link to its complete declaration."""
    links = page.locator(f"h4[id='{row['anchor']}'] + a.view-source")
    check('one specification link', links.count() == 1, count=links.count(), **where)
    if links.count() != 1:
        return
    links.first.click()
    page.wait_for_load_state()
    state = page.evaluate('''() => {
        const t = document.querySelector(':target');
        if (!t) return null;
        const r = t.getBoundingClientRect(), all = Array.from(document.querySelectorAll('.source-line'));
        const text = all.slice(all.indexOf(t)).map(e => e.textContent).join('');
        return {line: t.textContent, visible: r.bottom > 0 && r.top < innerHeight,
                declaration: text.slice(0, text.indexOf(');'))};
    }''')
    words = set(re.findall(r"'.'|\w+", re.sub(r'(?m)(?<!\')--.*$', '', (state or {}).get('declaration', '')).lower()))
    check('specification link reaches the complete declaration',
          state is not None and state['visible'] and
          re.match(rf"\s*type\s+{re.escape(row['name'])}\b", state['line'], re.I) is not None and
          {t.lower() for t in row['omitted_source_tokens']} <= words, state=state, **where)


def check_search(page, origin: str, check, row: dict, where: dict) -> None:
    """Find the declaration by every literal its rendering omits."""
    name = f"{row['package']}.{row['name']}"
    for literal in omitted_names(row):
        page.goto(f'{origin}/api/index.html')
        page.wait_for_function("document.getElementById('package-results').textContent.startsWith('Search public')")
        page.locator('#package-search').fill(f'{name} {literal}')
        found = page.locator('#documentation-search-results a', has_text=re.compile(f'^{re.escape(name)}$'))
        check('search offers the declaration', found.count() == 1, literal=literal, count=found.count(), **where)
        if found.count() != 1:
            continue
        found.first.click()
        heading = page.frame_locator('iframe[name=document-content]').locator(f"h4[id='{row['anchor']}']")
        heading.wait_for(state='visible')
        check('search result opens the declaration',
              heading.inner_text() == row['name'] and
              heading.evaluate('(e) => e.matches(":target") && e.getBoundingClientRect().top < innerHeight'),
              literal=literal, **where)


def run(root: Path, configuration: str, site: Path) -> dict:
    from playwright.sync_api import sync_playwright
    rows = projections(root, configuration, site)
    config = load(root, configuration)
    report = {'scope': 'source-verified declaration projections in an enhanced site',
              'projections': len(rows), 'rules': dict(sorted(Counter(r['rule'] for r in rows).items())),
              'checks': [], 'failures': []}
    server = ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    origin = f'http://127.0.0.1:{server.server_port}'

    def check(label, ok, **detail):
        report['checks'].append({'check': label, 'pass': bool(ok), **detail})
        if not ok:
            report['failures'].append({'check': label, **detail})

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for javascript in (True, False):
                context = browser.new_context(java_script_enabled=javascript)
                problems = []
                context.on('request', lambda r: r.url.startswith(origin) or r.url.startswith('data:')
                           or problems.append('off-origin request: ' + r.url))
                page = context.new_page()
                page.on('pageerror', lambda e: problems.append('page error: ' + str(e)))
                page.on('console', lambda m: m.type == 'error' and problems.append('console: ' + m.text))
                page.on('requestfailed', lambda r: problems.append('failed request: ' + r.url))
                for row in rows:
                    where = {'package': row['package'], 'name': row['name'], 'line': row['line'],
                             'rule': row['rule'], 'javascript': javascript}
                    page.goto(f"{origin}/api/{row['page']}")
                    links = page.locator(f"a[href='#{row['anchor']}']")
                    check('one summary link', links.count() == 1, count=links.count(), **where)
                    if links.count() != 1:
                        continue
                    links.first.click()
                    state = page.evaluate('''() => {
                        const t = document.querySelector(':target');
                        if (!t) return null;
                        const r = t.getBoundingClientRect();
                        let n = t.nextElementSibling;
                        while (n && n.tagName !== 'PRE') n = n.nextElementSibling;
                        return {id: t.id, tag: t.tagName, heading: t.textContent,
                                visible: r.bottom > 0 && r.top < innerHeight,
                                code: n ? n.querySelector('code').innerText : null};
                    }''')
                    check('fragment target is the projected heading',
                          state is not None and state['id'] == row['anchor'] and state['tag'] == 'H4'
                          and state['heading'] == row['name'] and state['visible'], state=state, **where)
                    rendered = (state or {}).get('code')
                    check('rendered declaration equals native text',
                          rendered is not None and rendered.rstrip('\n') == row['native'].rstrip('\n'),
                          rendered=rendered, native=row['native'], **where)
                    if 'renderer_lone_comma_lines' in row:
                        if config.source_view:
                            check_source(page, check, row, where)
                        if config.search and javascript:
                            check_search(page, origin, check, row, where)
                check('no page error or request problem', not problems, problems=problems, javascript=javascript)
                context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    report['status'] = 'pass' if rows and not report['failures'] else 'fail'
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', type=Path, required=True, help='project root of the configuration')
    parser.add_argument('--config', required=True, help='configuration path relative to --root')
    parser.add_argument('--site', type=Path, required=True, help='enhanced site to check (not modified)')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = run(args.root.resolve(), args.config, args.site.resolve())
    args.output.write_text(json.dumps(result, indent=1, sort_keys=True) + '\n')
    print(json.dumps({k: result[k] for k in ('status', 'projections', 'rules')}))
    raise SystemExit(0 if result['status'] == 'pass' else 2)
