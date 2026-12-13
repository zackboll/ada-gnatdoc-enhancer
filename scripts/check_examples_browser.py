#!/usr/bin/env python3
"""Chromium localhost-only qualification of generated, pinned consumer examples.

Requires the frozen release-qualification outputs. Playwright and Pillow are
test tools only, never enhancer dependencies. Screenshots/results are retained.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from browser_capture import (CAPTURE_BACKEND, capture, compare, environment, launch_options, new_context,
                             require, serve, write_json)
from check_browser_reproducibility import PAGES, frozen_inputs


def run(workspace, output):
    from playwright.sync_api import sync_playwright

    inputs = frozen_inputs(workspace)
    output.mkdir(parents=True, exist_ok=False)
    write_json(output/'input-manifests.json', inputs)
    results = dict(cases=[], legacy_comparisons=[], runtime_errors=[], unexpected_requests=[])
    try:
        with serve(workspace) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch(**launch_options('default'))
            try:
                for width in (1280, 390):
                    for theme in ('light', 'dark'):
                        for javascript in (True, False):
                            context = browser.new_context(viewport=dict(width=width, height=900),
                                                          color_scheme=theme, java_script_enabled=javascript,
                                                          permissions=['clipboard-read', 'clipboard-write'])
                            def request(route):
                                if not route.request.url.startswith(base + '/'):
                                    results['unexpected_requests'].append(route.request.url); route.abort()
                                else:
                                    route.continue_()
                            context.route('**/*', request)
                            page = context.new_page()
                            page.on('pageerror', lambda error: results['runtime_errors'].append(str(error)))
                            for name, relative in (('landing', 'index.html'), ('guide', 'guides/ownership-and-views.html'),
                                                   ('literals', 'guides/sparse-and-persistence-guide.html')):
                                url = base + '/candidate/core-search/enabled/' + relative
                                baseline = context.new_page()
                                require(baseline.goto(base + '/baseline/core-search/site/' + relative).status == 200,
                                        f'baseline navigation failed: {relative}')
                                expected = baseline.locator('pre').all_text_contents(); baseline.close()
                                require(page.goto(url).status == 200, f'candidate navigation failed: {url}')
                                require(page.locator('pre').all_text_contents() == expected, f'changed example text: {url}')
                                require(page.evaluate('document.documentElement.scrollWidth <= innerWidth'),
                                        f'page overflow at {width}: {relative}')
                                colors = {}
                                for token in ('keyword', 'comment', 'string', 'character', 'attribute', 'number', 'operator'):
                                    locator = page.locator('.ada-example .ada-' + token)
                                    if locator.count():
                                        locator.first.scroll_into_view_if_needed()
                                        require(locator.first.is_visible(), f'hidden token: {token}')
                                        colors[token] = locator.first.evaluate('(e) => getComputedStyle(e).color')
                                        require(colors[token] != locator.first.evaluate(
                                            '(e) => getComputedStyle(e.closest("pre")).color'), f'uncolored token: {token}')
                                block = page.locator('pre.ada-example').first
                                original = block.text_content()
                                # Browser selection, then actual keyboard/clipboard copy.
                                block.evaluate('(e) => {const r=document.createRange();r.selectNodeContents(e);const s=getSelection();s.removeAllRanges();s.addRange(r)}')
                                require(page.evaluate('getSelection().toString()') == original, 'changed selection text')
                                page.keyboard.press('Control+c')
                                require(page.evaluate('navigator.clipboard.readText()') == original, 'changed clipboard text')
                                link = page.locator('.ada-example a.ada-api-reference').first
                                destination = None
                                if link.count():
                                    destination = urljoin(url, link.get_attribute('href'))
                                    link.focus()
                                    require(link.evaluate('(e) => document.activeElement === e'), 'link did not receive focus')
                                    require(link.evaluate('(e) => getComputedStyle(e).outlineStyle') != 'none', 'no focus outline')
                                    page.keyboard.press('Enter'); page.wait_for_url(destination)
                                    fragment = urlsplit(destination).fragment
                                    require(page.locator('[id="' + fragment + '"]').count() == 1, 'ambiguous or missing anchor')
                                    page.goto(url)
                                screenshot = f'{name}-{width}-{theme}-js{int(javascript)}.png'
                                if colors.get('string'):
                                    page.locator('.ada-example .ada-string').first.scroll_into_view_if_needed()
                                elif colors.get('comment'):
                                    page.locator('.ada-example .ada-comment').first.scroll_into_view_if_needed()
                                else:
                                    page.locator('pre.ada-example').first.scroll_into_view_if_needed()
                                page.screenshot(path=str(output/screenshot), full_page=False)
                                results['cases'].append(dict(page=name, width=width, height=900, theme=theme,
                                                             javascript=javascript, colors=colors,
                                                             destination=destination, exact_text=True, clipboard=True,
                                                             no_page_overflow=True, screenshot=screenshot))
                            context.close()
            finally:
                browser.close()
            # Apply the chosen raster backend only to the independent visual
            # comparison, not the existing interactive browser checks above.
            options = launch_options(CAPTURE_BACKEND)
            browser = playwright.chromium.launch(**options)
            try:
                write_json(output/'environment.json', environment(browser, options))
                for width in (1280, 390):
                    for theme in ('light', 'dark'):
                        for javascript in (True, False):
                            for relative in PAGES:
                                stem = f'legacy-{relative.replace("/", "-")}-{width}-{theme}-js{int(javascript)}'
                                order = [f'{stem}-{side}' for side in ('baseline', 'candidate')]
                                captures = []
                                for side, identity in zip(('baseline', 'candidate'), order):
                                    context = new_context(browser, width, theme, javascript)
                                    try:
                                        url = f'{base}/{side}/core-search/site/{relative}'
                                        captures.append(capture(context, url, output/f'{identity}.png', width=width,
                                                                theme=theme, javascript=javascript, identity=identity))
                                    finally:
                                        context.close()
                                report = compare(output, stem, captures, order)
                                results['legacy_comparisons'].append(dict(
                                    page=relative, width=width, height=900, theme=theme, javascript=javascript,
                                    passed=report['passed'], screenshot_bytes_equal=report['screenshot_bytes_equal'],
                                    evidence=f'{stem}-comparison.json'))
                                for record in captures:
                                    for event in ('runtime_errors', 'unexpected_requests'):
                                        results[event].extend(record['events'][event])
            finally:
                browser.close()
        require(not results['runtime_errors'], results['runtime_errors'])
        require(not results['unexpected_requests'], results['unexpected_requests'])
        comparisons = results['legacy_comparisons']
        require(len(comparisons) == 24 and all(case['passed'] for case in comparisons),
                f'legacy presentation failed; see comparison evidence in {output}')
        require(len(results['cases']) == 24, 'incomplete interactive examples matrix')
        observed = {token for case in results['cases'] for token in case['colors']}
        require({'keyword', 'comment', 'string', 'attribute'} <= observed, 'incomplete syntax token coverage')
    finally:
        write_json(output/'results.json', results)
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.workspace.resolve(), args.output.resolve())