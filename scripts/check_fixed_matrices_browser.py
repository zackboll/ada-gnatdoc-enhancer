#!/usr/bin/env python3
"""Exercise the authentic fixed-matrix publication under the Core URL prefix."""
import argparse
from functools import partial
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from threading import Thread

from ada_gnatdoc_enhancer.generic_instances import ANCHOR
from ada_gnatdoc_enhancer.util import require, sorted_json
from check_nested_packages_browser import Quiet


def run(site, evidence, affine=False):
    from playwright.sync_api import expect, sync_playwright

    evidence.mkdir(parents=True, exist_ok=False)
    records = json.loads((site/'api/gnatdoc-search-index.json').read_bytes())['records']
    names = ['OpenCV.Core.Float32_Matx3x3', 'OpenCV.Core.Float64_Matx3x3']
    wanted = {'Quaternions': ('From_Rotation_Matrix', 'To_Rotation_Matrix'),
              'Float32_Matx3x3_Conversions': ('To_Mat', 'To_Matx3x3')}
    if affine:
        names += ['OpenCV.Core.Float32_Matx4x4', 'OpenCV.Core.Float64_Matx4x4']
        wanted['Affine_Transforms'] = ('From_Matrix', 'From_Linear', 'Linear_Part',
                                       'Rotate_By_Matrix', 'To_Matrix')
    wanted = {f'OpenCV.Core.{package}.{operation}'
              for package, operations in wanted.items() for operation in operations}
    packages = {r['name']: r['href'] for r in records if r['kind'] == 'package'}
    require(len({packages[n] for n in names}) == len(names), 'shared matrix destination')
    require(not any(r['name'] in {n + '.Matrix' for n in names} for r in records),
            'synthetic instance member entered native search')
    operations = [r for r in records if r['name'] in wanted]
    require(len(operations) == len({r['href'] for r in operations}) == (16 if affine else 6),
            'bad matrix operation search inventory')
    report = dict(views=[], errors=[], external_requests=[])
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
                for width in (1280, 390):
                    for theme in ('light', 'dark'):
                        context = browser.new_context(viewport={'width': width, 'height': 850}, color_scheme=theme)

                        def local_only(route):
                            if route.request.url.startswith(prefix):
                                route.continue_()
                            else:
                                report['external_requests'].append(route.request.url)
                                route.abort()

                        context.route('**/*', local_only)
                        page = context.new_page()
                        page.on('pageerror', lambda error: report['errors'].append(str(error)))
                        frame = page.frame_locator('iframe[name=document-content]')

                        def at(destination):
                            page.wait_for_function('url => document.querySelector("iframe").contentWindow.location.href === url',
                                                   arg=prefix+destination)

                        def source_view(link, filename, needle, backlink):
                            link.click()
                            page.wait_for_url(re.compile(r'/source/public/' + re.escape(filename) + r'\.html#L\d+$'))
                            line = page.url.rpartition('#')[2]
                            expect(page.locator('#'+line)).to_contain_text(needle)
                            expect(page.get_by_role('link', name='Back to API documentation')).to_have_attribute(
                                'href', '../../'+backlink)
                            page.get_by_role('link', name='Back to API documentation').click()
                            page.wait_for_url(prefix+backlink)

                        page.goto(prefix+'index.html')
                        for name in names:
                            page.get_by_role('link', name=name, exact=True).click()
                            at(packages[name])
                            expect(frame.locator('h1')).to_have_text(name)
                            summary = frame.locator('#'+ANCHOR)
                            element, shape = name.rsplit('.', 1)[1].split('_Matx')
                            rows, columns = shape.split('x')
                            expect(summary).to_contain_text(f'{rows} × {columns} array of {element}_Value')
                            copy_link = summary.get_by_role('link', name=names[0]+'_Conversions', exact=True)
                            expect(copy_link).to_have_count(int(name == names[0]))
                            if name == names[0]:
                                copy_link.click()
                                at(packages[name+'_Conversions'])
                                page.go_back()
                                at(packages[name])
                            summary.get_by_role('link', name='Matrix', exact=True).click()
                            at(packages['OpenCV.Core.Fixed_Matrices'] + '#' +
                               next(r['href'].split('#')[1] for r in records
                                    if r['name'] == 'OpenCV.Core.Fixed_Matrices.Matrix'))
                            page.go_back()
                            at(packages[name])
                            page.screenshot(path=str(evidence/f'{width}-{theme}-{name.rsplit(".", 1)[1]}.png'))
                            source_view(frame.get_by_role('link', name='View specification'),
                                        name.lower().replace('.', '-')+'.ads', 'package '+name, packages[name])
                            page.goto(prefix+'index.html')
                            page.locator('#package-search').fill(name)
                            page.locator('#documentation-search-results').get_by_role('link', name=name, exact=True).click()
                            at(packages[name])
                        for r in operations:
                            name = next(n for n in names if n+'.Matrix' in r['text'])
                            search = page.locator('#package-search')
                            search.fill(r['name'])
                            page.locator('#documentation-search-results').get_by_role('link', name=r['label'], exact=True).click()
                            at(r['href'])
                            filename, _, anchor = r['href'].partition('#')
                            heading = frame.locator(f'h4[id="{anchor}"]')
                            operation = r['name'].rsplit('.', 1)[1]
                            expect(heading).to_have_text(operation)
                            link = heading.locator('xpath=following-sibling::pre[1]').locator(f'a[data-type="{name.lower()}.matrix"]')
                            link.click()
                            at(packages[name]+'#'+ANCHOR)
                            page.go_back()
                            at(r['href'])
                            unit = r['name'].rsplit('.', 1)[0].lower().replace('.', '-')
                            for extension, label in (('ads', 'View specification'), ('adb', 'View body')):
                                # Only this operation's own links, never the next one's.
                                source = heading.locator(
                                    f'xpath=following-sibling::a[normalize-space()="{label}"]'
                                    f'[preceding-sibling::h4[1][@id="{anchor}"]]')
                                # From_Linear bodies are a recorded profile omission.
                                present = not (extension == 'adb' and operation == 'From_Linear')
                                expect(source).to_have_count(int(present))
                                if not present:
                                    continue
                                source_view(source, unit+'.'+extension, operation, filename)
                                page.goto(prefix+'index.html')
                                page.locator('#package-search').fill(r['name'])
                                page.locator('#documentation-search-results').get_by_role(
                                    'link', name=r['label'], exact=True).click()
                                at(r['href'])
                        report['views'].append(dict(width=width, theme=theme, matrices=names,
                                                    operation_anchors=[r['href'] for r in operations]))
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
    parser.add_argument('--affine', action='store_true',
                        help='CORE-AFFINE-001 site: require the two 4x4 matrices and affine operations')
    args = parser.parse_args()
    run(args.site, args.evidence, args.affine)