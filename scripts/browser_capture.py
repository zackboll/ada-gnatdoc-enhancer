"""Test-only Chromium capture and exact-PNG evidence for historical examples."""
from __future__ import annotations

from contextlib import contextmanager
import functools
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import threading
from time import monotonic
from urllib.parse import urlsplit


CAPTURE_BACKEND = 'no-partial-raster'


class CaptureError(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise CaptureError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def serve(workspace):
    server = ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(workspace)))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}'
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def launch_options(backend):
    options = {'headless': True}
    if os.environ.get('CHROMIUM_PATH'):
        options['executable_path'] = os.environ['CHROMIUM_PATH']
    if backend == 'software':
        options['args'] = ['--disable-gpu-rasterization']
    elif backend == 'software-compositor':
        options['args'] = ['--disable-gpu']
    elif backend == 'existing-surface':
        # Isolate Playwright's opt-in to Chromium's new CDP screenshot surface.
        options['ignore_default_args'] = ['--enable-features=CDPScreenshotNewSurface']
        options['args'] = ['--disable-features=CDPScreenshotNewSurface']
    elif backend == 'single-raster-thread':
        options['args'] = ['--num-raster-threads=1']
    elif backend == CAPTURE_BACKEND:
        options['args'] = ['--disable-partial-raster']
    elif backend == 'single-threaded-compositor':
        options['args'] = ['--disable-threaded-compositing']
    elif backend == 'all-compositor-stages':
        options['args'] = ['--run-all-compositor-stages-before-draw']
    elif backend == 'no-skia-runtime-opts':
        options['args'] = ['--disable-skia-runtime-opts']
    elif backend == 'full-chromium':
        options['channel'] = 'chromium'
    return options


def environment(browser, options):
    cdp = browser.new_browser_cdp_session()
    try:
        identity = cdp.send('Browser.getVersion')
        processes = cdp.send('SystemInfo.getProcessInfo')['processInfo']
        try:
            gpu = cdp.send('SystemInfo.getInfo')
        except Exception as error:
            gpu = {'unavailable': str(error)}
    finally:
        cdp.detach()
    # Headless shell can withhold Browser.getBrowserCommandLine over CDP.
    # Inspect the launched process, not Playwright's full-Chromium default path.
    process = next(p for p in processes if p['type'] == 'browser')
    proc = Path('/proc') / str(process['id'])
    # Chromium may rewrite argv into a single process title; preserve it as seen.
    config = [os.fsdecode(arg) for arg in (proc/'cmdline').read_bytes().rstrip(b'\0').split(b'\0')]
    executable = (proc/'exe').resolve(strict=True)
    fonts = subprocess.run(['fc-list', '--format', '%{file}\t%{family}\t%{style}\n'],
                           capture_output=True, text=True, timeout=10, check=True).stdout
    inventory = []
    for row in sorted(set(fonts.splitlines())):
        path, _, names = row.partition('\t')
        inventory.append({'path': path, 'names': names, 'sha256': sha(Path(path).read_bytes())})
    return dict(python=sys.version, playwright=version('playwright'), pillow=version('Pillow'),
                platform=platform.platform(), os=platform.freedesktop_os_release(),
                chromium=identity, options=options, command_line=config, processes=processes, gpu=gpu,
                executable=str(executable), executable_sha256=sha(executable.read_bytes()), fonts=inventory,
                ci={key: os.environ.get(key) for key in ('GITHUB_SHA', 'GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT',
                                                        'ImageOS', 'ImageVersion')})


def new_context(browser, width, theme, javascript, legacy=False):
    options = dict(viewport=dict(width=width, height=900), color_scheme=theme,
                   java_script_enabled=javascript, permissions=['clipboard-read', 'clipboard-write'])
    if not legacy:
        options.update(device_scale_factor=1, service_workers='block')
    return browser.new_context(**options)


def watch(context, origin, events):
    """Watch all pages (including popups) and subresources in this context."""
    def route_request(route):
        if route.request.url.startswith(origin + '/'):
            route.continue_()
        else:
            events['unexpected_requests'].append(route.request.url)
            route.abort()

    listeners = {
        'weberror': lambda event: events['runtime_errors'].append(str(event.error)),
        'requestfailed': lambda request: events['failed_requests'].append(
            dict(url=request.url, failure=request.failure)),
        'response': lambda response: events['http_errors'].append(
            dict(url=response.url, status=response.status)) if response.status >= 400 else None,
    }
    context.route('**/*', route_request)
    for event, listener in listeners.items():
        context.on(event, listener)

    def stop():
        context.unroute('**/*', route_request)
        for event, listener in listeners.items():
            context.remove_listener(event, listener)
    return stop


STATE = r'''() => {
    const describe = e => ({ tag: e.tagName, id: e.id, className: String(e.className),
        rect: e.getBoundingClientRect().toJSON(),
        styles: Object.fromEntries(['font', 'color', 'backgroundColor', 'borderColor', 'borderWidth',
            'borderRadius', 'transform', 'translate', 'zoom', 'boxSizing', 'display'].map(k => [k,
            getComputedStyle(e)[k]])), scroll: [e.scrollLeft, e.scrollTop] });
    const search = document.querySelector('#package-search');
    const geometry = [];
    for (let e = search; e; e = e.parentElement) geometry.push(describe(e));
    const v = visualViewport;
    return { url: location.href, ready: document.readyState, visibility: document.visibilityState,
        focused: document.hasFocus(), active: document.activeElement && describe(document.activeElement),
        scroll: [scrollX, scrollY], viewport: [innerWidth, innerHeight], dpr: devicePixelRatio,
        visual: [v.width, v.height, v.scale, v.offsetLeft, v.offsetTop, v.pageLeft, v.pageTop],
        dark: matchMedia('(prefers-color-scheme: dark)').matches,
        fonts: document.fonts.status, faces: Array.from(document.fonts, f => [f.family, f.status]),
        animations: document.getAnimations().map(a => [a.playState, a.pending]), geometry,
        frames: Array.from(document.querySelectorAll('iframe, frame'), e =>
            ({src: e.getAttribute('src'), ...describe(e)})) };
}'''


def snapshot(page):
    # Synchronous automation evaluation does not enable document scripts in a
    # JS-off context and does not depend on timers, font promises or rAF there.
    return [dict(main=frame == page.main_frame, **frame.evaluate(STATE)) for frame in page.frames]


def selected_fonts(page):
    session = page.context.new_cdp_session(page)
    try:
        session.send('DOM.enable')
        session.send('CSS.enable')
        root = session.send('DOM.getDocument')['root']['nodeId']
        selection = {}
        for selector in ('#package-search', 'label[for="package-search"]', 'body'):
            node = session.send('DOM.querySelector', {'nodeId': root, 'selector': selector})['nodeId']
            if node:
                selection[selector] = session.send('CSS.getPlatformFontsForNode', {'nodeId': node})['fonts']
        return selection
    finally:
        session.detach()


def ready(page, url, javascript, width, theme, remaining):
    page.bring_to_front()
    response = page.goto(url, wait_until='load', timeout=remaining())
    require(response is not None and response.status == 200, f'navigation did not return HTTP 200: {url}')
    if javascript and url.endswith('/api/index.html'):
        # Enhancer navigation replaces the initial about:blank frame. Waiting
        # for the old frame's load is not evidence that the routed frame loaded.
        page.wait_for_function('''() => {
            const frame = document.querySelector('iframe');
            return frame && frame.contentDocument && frame.contentDocument.URL !== 'about:blank' &&
                frame.contentDocument.readyState === 'complete';
        }''', polling=25, timeout=remaining())
    for frame in page.frames:
        frame.wait_for_load_state('load', timeout=remaining())
    if javascript:
        # Numeric polling and Playwright timeouts, not an unbounded promise
        # awaiting a frame that might stop receiving animation callbacks.
        for frame in page.frames:
            frame.wait_for_function("document.readyState === 'complete' && "
                                    "document.visibilityState === 'visible' && document.fonts.status === 'loaded'",
                                    polling=25, timeout=remaining())
        previous = snapshot(page)
        for _ in range(4):
            # Two foreground animation frames between samples, bounded by the
            # same deadline (even if the callback is never delivered).
            page.evaluate('''() => {
                const tick = window.__qualificationPaint = {done: false};
                requestAnimationFrame(() => requestAnimationFrame(() => { tick.done = true; }));
            }''')
            page.wait_for_function('window.__qualificationPaint.done', polling=25, timeout=remaining())
            current = snapshot(page)
            if current == previous:
                break
            previous = current
        else:
            raise CaptureError('frame/layout state did not stabilize')
    else:
        current = snapshot(page)
    validate_state(current, width, theme)
    return current


def validate_state(state, width, theme):
    require(len([frame for frame in state if frame['main']]) == 1, 'missing or ambiguous main frame')
    for frame in state:
        require(frame['ready'] == 'complete' and frame['visibility'] == 'visible' and frame['fonts'] == 'loaded',
                f"frame not ready: {frame['url']}")
    main = next(frame for frame in state if frame['main'])
    require(main['focused'] and main['scroll'] == [0, 0] and main['viewport'] == [width, 900]
            and main['dpr'] == 1 and main['dark'] == (theme == 'dark'), 'unexpected main-frame capture state')


def capture(context, url, path, *, width, theme, javascript, identity, legacy=False, timeout=10000):
    record = dict(identity=identity, url=url, viewport=[width, 900], theme=theme,
                  javascript=javascript, png=path.name, error=None,
                  events={k: [] for k in ('unexpected_requests', 'runtime_errors', 'failed_requests', 'http_errors')})
    metadata = path.with_suffix('.json')
    require(not path.exists() and not metadata.exists(), f'capture evidence already exists: {path}')
    target = urlsplit(url)
    stop = watch(context, f'{target.scheme}://{target.netloc}', record['events'])
    page = None
    expires = monotonic() + timeout / 1000

    def remaining():
        ms = int((expires - monotonic()) * 1000)
        require(ms > 0, f'capture readiness deadline exceeded: {url}')
        return ms

    try:
        page = context.new_page()
        page.set_default_timeout(timeout)
        if legacy:
            page.goto(url, wait_until='networkidle', timeout=remaining())
            for frame in page.frames:
                frame.wait_for_load_state('load', timeout=remaining())
            page.wait_for_timeout(250)
        else:
            record['ready_state'] = ready(page, url, javascript, width, theme, remaining)
        record['platform_fonts'] = selected_fonts(page)
        record['state'] = snapshot(page)
        if not legacy:
            validate_state(record['state'], width, theme)
            require(record['state'] == record['ready_state'], 'page state changed after readiness')
        png = page.screenshot(animations='disabled', caret='hide', timeout=remaining())
        path.write_bytes(png)
        record['sha256'] = sha(png)
        require(png.startswith(b'\x89PNG\r\n\x1a\n') and png[12:16] == b'IHDR' and
                (int.from_bytes(png[16:20]), int.from_bytes(png[20:24])) == (width, 900),
                'unexpected screenshot format or dimensions')
        require(not any(record['events'].values()), f"capture browser errors: {record['events']}")
    except Exception as error:
        record['error'] = f'{type(error).__name__}: {error}'
        if page is not None and not page.is_closed() and 'state' not in record:
            try:
                record['state'] = snapshot(page)
            except Exception as diagnostic_error:
                record['state_error'] = str(diagnostic_error)
    finally:
        try:
            if page is not None:
                page.close()
        finally:
            try:
                stop()
            finally:
                write_json(metadata, record)
    return record


def pixel_difference(left, right, output):
    from PIL import Image

    with Image.open(left) as a, Image.open(right) as b:
        require(a.format == b.format == 'PNG', 'capture files must be PNGs')
        a, b = a.convert('RGBA'), b.convert('RGBA')
    width, height = max(a.width, b.width), max(a.height, b.height)
    image = Image.new('RGB', (width, height))
    pixels, bounds, maxima = 0, [width, height, 0, 0], [0, 0, 0, 0]
    for y in range(height):
        for x in range(width):
            p = a.getpixel((x, y)) if x < a.width and y < a.height else None
            q = b.getpixel((x, y)) if x < b.width and y < b.height else None
            if p == q:
                continue
            pixels += 1
            bounds = [min(bounds[0], x), min(bounds[1], y), max(bounds[2], x + 1), max(bounds[3], y + 1)]
            deltas = [abs(i - j) for i, j in zip(p, q)] if p is not None and q is not None else [255] * 4
            maxima = list(map(max, zip(maxima, deltas)))
            image.putpixel((x, y), (255, 0, 255))
    image.save(output)
    return dict(dimensions=[list(a.size), list(b.size)], differing_pixels=pixels,
                max_rgba=maxima, bounds=bounds if pixels else None, difference_image=output.name,
                kind='dimensions' if a.size != b.size else 'pixels' if pixels else 'encoding-only')


def compare(output, stem, records, expected_order, *, equal=True):
    """Retain side evidence and fail closed on missing, reordered or reused captures."""
    report = dict(order=expected_order, captures=records, expected_equal=equal,
                  screenshot_bytes_equal=None, passed=False)
    try:
        require(len(records) == len(expected_order) == 2, 'incomplete comparison')
        require(records[0]['identity'] != records[1]['identity'] and records[0]['png'] != records[1]['png'],
                'duplicate capture identity or PNG')
        require([record['identity'] for record in records] == list(expected_order), 'wrong capture order')
        paths = [output / record['png'] for record in records]
        data = []
        for path, record in zip(paths, records):
            require(path.with_suffix('.json').is_file() and
                    json.loads(path.with_suffix('.json').read_text()) == record, 'missing or inconsistent side record')
            require(path.is_file() and 'sha256' in record, f"missing PNG for {record['identity']}: {record['error']}")
            png = path.read_bytes()
            require(sha(png) == record['sha256'], f'PNG digest mismatch: {path}')
            data.append(png)
        report['screenshot_bytes_equal'] = data[0] == data[1]
        if not report['screenshot_bytes_equal']:
            report['difference'] = pixel_difference(*paths, output / f'{stem}-difference.png')
        for record in records:
            require(not record['error'] and record.get('state') and not any(record['events'].values()),
                    f"capture failed: {record['identity']}: {record['error'] or record['events']}")
        require(report['screenshot_bytes_equal'] == equal, 'unexpected exact PNG comparison result')
        if not equal:
            require(report['difference']['kind'] == 'pixels', 'negative control must change actual pixels')
        report['passed'] = True
    except Exception as error:
        report['error'] = f'{type(error).__name__}: {error}'
    write_json(output / f'{stem}-comparison.json', report)
    return report