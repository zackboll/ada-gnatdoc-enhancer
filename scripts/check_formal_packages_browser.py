#!/usr/bin/env python3
"""Follow formal package members in Chromium, with and without JavaScript."""
import argparse
from functools import partial
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Thread

from ada_gnatdoc_enhancer.util import require, sorted_json
from check_nested_packages_browser import Quiet

CORE = 'OpenCV.Core.'
VECTOR, MATRIX = CORE + 'Vectors.Vector', CORE + 'Fixed_Matrices.Matrix'
Q, A, D = (CORE + 'Generic_' + n for n in ('Quaternions', 'Affine_Transforms', 'Dual_Quaternions'))
# (operation, formal package shown on its page, template declaration its member links to)
CASES = {'quaternions': [(Q + '.From_Rotation_Matrix', 'Matrices', MATRIX), (Q + '.Rotate', 'Vectors', VECTOR),
                         (Q + '.Rotations.Rotate', 'Quantity_Vectors', VECTOR),
                         (Q + '.Angles.To_Rotation_Vector', 'Angle_Vectors', VECTOR),
                         (CORE + 'Generic_Matrix_Vector_Products.Rotate', 'Vectors', VECTOR)]}
CASES['affine'] = CASES['quaternions'] + [
    (A + '.From_Quaternion', 'Quaternions', Q + '.Quaternion'), (A + '.Transform_Point', 'Positions', VECTOR),
    (A + '.Free_Vectors.Transform_Vector', 'Quantities', VECTOR),
    (A + '.Homogeneous.To_Matrix', 'Homogeneous_Matrices', MATRIX)]
CASES['dual'] = CASES['affine'] + [
    (D + '.To_Affine', 'Affines', A + '.Transform'), (D + '.Sclerp', 'Quaternions', Q + '.Fraction'),
    (D + '.Free_Vectors.Transform_Vector', 'Quantities', VECTOR), (D + '.Homogeneous.From_Matrix', 'Matrix4', MATRIX)]


def run(site, evidence, corpus):
    from playwright.sync_api import expect, sync_playwright

    evidence.mkdir(parents=True, exist_ok=False)
    records = {r['name']: r for r in json.loads((site/'api/gnatdoc-search-index.json').read_bytes())['records']}
    view = json.loads((site/'api/presentation.json').read_bytes())['source_view']['files']
    lines = {e['anchor']: (u['source'], e['line']) for u in view for g in (u, *u.get('nested_packages', ()))
             for e in g['declarations'] if e['anchor']}
    report = dict(corpus=corpus, views=[], errors=[], external_requests=[])
    with TemporaryDirectory() as directory, ThreadingHTTPServer(
            ('127.0.0.1', 0), partial(Quiet, directory=directory)) as server:
        shutil.copytree(site, Path(directory)/'opencv_core_ada')
        prefix = f'http://127.0.0.1:{server.server_port}/opencv_core_ada/api/'
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'))
                report['chromium'] = browser.version
                for javascript in (True, False):
                    for width, theme in ((1280, 'light'), (390, 'dark')):
                        context = browser.new_context(viewport={'width': width, 'height': 850}, color_scheme=theme,
                                                      java_script_enabled=javascript)

                        def local_only(route):
                            if route.request.url.startswith(prefix):
                                route.continue_()
                            else:
                                report['external_requests'].append(route.request.url)
                                route.abort()

                        context.route('**/*', local_only)
                        page = context.new_page()
                        page.on('pageerror', lambda error: report['errors'].append(str(error)))
                        view = dict(javascript=javascript, width=width, theme=theme, operations=[])
                        report['views'].append(view)
                        for name, formal, target in CASES[corpus]:
                            here, there = records[name]['href'], records[target]['href']
                            anchor = here.partition('#')[2]
                            if javascript:
                                page.goto(prefix + 'index.html')
                                page.locator('#package-search').fill(name)
                                page.locator('#documentation-search-results').get_by_role(
                                    'link', name=records[name]['label'], exact=True).click()
                                content = page.frame_locator('iframe[name=document-content]')
                            else:
                                page.goto(prefix + here)
                                content = page

                            def at(destination):
                                if javascript:
                                    page.wait_for_function(
                                        'url => document.querySelector("iframe").contentWindow.location.href === url',
                                        arg=prefix + destination)
                                else:
                                    page.wait_for_url(prefix + destination)

                            at(here)
                            expect(content.locator('h1')).to_have_text(name.rpartition('.')[0])
                            expect(content.locator('.generic-instance-summary')).to_have_count(0)
                            declared = content.locator('h4').get_by_text(formal, exact=True)
                            expect(declared).to_have_count(1)
                            expect(declared.locator('xpath=following-sibling::pre[1]')).to_contain_text(
                                f'with package {formal} is new')
                            heading = content.locator(f'h4[id="{anchor}"]')
                            heading.locator('xpath=following-sibling::pre[1]').locator(
                                f'a[data-type="{target.lower()}"]').first.click()
                            at(there)
                            expect(content.locator(f'h4[id="{there.partition("#")[2]}"]')).to_have_text(
                                target.rpartition('.')[2])
                            page.go_back()
                            at(here)
                            source, line = lines[anchor]
                            heading.locator('xpath=following-sibling::a[normalize-space()="View specification"][1]').click()
                            page.wait_for_url(prefix + f'source/{source}.html#L{line}')
                            expect(page.locator(f'#L{line}')).to_contain_text(name.rpartition('.')[2])
                            page.screenshot(path=str(evidence/f"{'js' if javascript else 'nojs'}-{width}-{len(view['operations'])}.png"))
                            page.get_by_role('link', name='Back to API documentation', exact=True).click()
                            page.wait_for_url(prefix + '*.html')
                            view['operations'].append(dict(name=name, href=here, member=target, destination=there))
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
    parser.add_argument('--evidence', required=True, type=Path)
    parser.add_argument('--corpus', required=True, choices=sorted(CASES))
    args = parser.parse_args()
    run(args.site, args.evidence, args.corpus)
    print('formal package navigation verified:', args.corpus)
