#!/usr/bin/env python3
"""Maintained Chromium history-restoration request/frame correlation.

During a searched Back action Chromium's native session-history restoration and
the router can both request the same native page in the ``document-content``
iframe. One of those document requests may then be cancelled
(``net::ERR_ABORTED``) and replaced. This module accounts for such a
cancellation only when raw Chrome DevTools Protocol (CDP) observations
establish all of the following inside the same Back action:

* the cancelled request is a GET for the expected native document in the
  intended ``document-content`` iframe, with its own request and loader IDs;
* a distinct replacement request for the same document in the same iframe
  received a successful HTTP response and finished loading;
* the replacement's loader is the loader committed to the iframe, and the
  iframe is a child of the restored top-level page;
* the iframe shows the exact expected declaration anchor before Forward;
* the Back action belongs to a completed searched navigation journey.

Every completed searched journey must have exactly one recorded Back action
with a valid, nonempty observation window, and every recorded Back action must
belong to a distinct completed searched journey. Every observed request
failure must be accounted for. A failure outside a recorded Back action, or one
that does not meet every condition, is an unmatched failure and rejects the
campaign. The number of cancellations is timing dependent and zero is
acceptable. This is qualification tooling only; it does not change shipping
browser assets or the BROWSER-001 screenshot gate.
"""
import json
from urllib.parse import urldefrag

FRAME = 'document-content'
KEY = ('anchor', 'width', 'theme', 'javascript')


class RestorationError(ValueError):
    """A request failure that the evidence does not account for."""


def require(condition, message):
    if not condition:
        raise RestorationError(message)


def key(row):
    return tuple(row[name] for name in KEY)


def document(url):
    return urldefrag(url).url


def inside(window, event):
    return window['start'] <= event['seq'] < window['stop']


def bounded(window, length):
    """A Back action observes a nonempty half-open range of its page's events."""
    start, stop = window.get('start'), window.get('stop')
    integral = all(isinstance(value, int) and not isinstance(value, bool) for value in (start, stop))
    return integral and 0 <= start < stop <= length


def classify(events, window):
    """Return the correlated pair for one Back action, or None without a failure.

    ``events`` is the complete raw observation stream of one page and
    ``window`` one recorded Back action. Raises RestorationError if any
    condition is not established by the raw events.
    """
    require(window['restored'] == window['expected'] == window['playwright_url'],
            'restored iframe is not at the exact expected declaration anchor')
    require(window['top_url'] == window['bookmark'], 'restored top-level page is not the searched bookmark')
    failures = [e for e in events if e['kind'] == 'failed' and inside(window, e)]
    if not failures:
        return None
    require(len(failures) == 1, 'multiple unmatched request failures in one Back action')
    aborted, = failures
    require(aborted.get('type') == 'Document' and aborted.get('errorText') == 'net::ERR_ABORTED' and
            aborted.get('canceled') is True, 'request failure is not a cancelled document navigation')

    def request(event, label):
        rows = [e for e in events if e['kind'] == 'request' and e['requestId'] == event['requestId']]
        require(len(rows) == 1, f'missing, duplicate or redirected {label} request')
        row, = rows
        require(row['seq'] < event['seq'] and row.get('type') == 'Document' and row.get('method') == 'GET' and
                document(row['url']) == window['document'] and row.get('loaderId'),
                f'{label} request is not a GET for the expected native document')
        require(row.get('frameId') == window['iframe'], f'{label} request is not in the intended {FRAME} iframe')
        require(inside(window, row), f'{label} request is outside the corresponding Back action')
        return row

    cancelled = request(aborted, 'cancelled')
    # Later journeys legitimately revisit the same native page; only this Back action is evidence.
    later = [e for e in events if e['kind'] == 'response' and e.get('type') == 'Document' and
             document(e['url']) == window['document'] and e['requestId'] != cancelled['requestId'] and
             e['seq'] > cancelled['seq']]
    replies = [e for e in later if inside(window, e)]
    require(replies or not later, 'replacement is outside the corresponding Back action')
    require(len(replies) == 1, 'missing or ambiguous replacement response')
    response, = replies
    require(response.get('frameId') == window['iframe'], f'replacement is not in the intended {FRAME} iframe')
    replacement = request(response, 'replacement')
    require(replacement['loaderId'] != cancelled['loaderId'] and response.get('loaderId') == replacement['loaderId'],
            'cancelled and replacement loader identities are not distinct')
    require(200 <= response.get('status', 0) < 300, 'replacement HTTP response was not successful')
    finished = [e for e in events if e['kind'] == 'finished' and e['requestId'] == replacement['requestId']]
    require(len(finished) == 1 and inside(window, finished[0]) and
            finished[0]['seq'] > max(response['seq'], aborted['seq']),
            'replacement request did not complete after the cancellation in the Back action')
    commits = [e for e in events if e['kind'] == 'frame' and e.get('id') == window['iframe'] and
               e.get('parentId') == window['top_frame'] and e.get('name') == FRAME and
               e.get('loaderId') == replacement['loaderId'] and document(e['url']) == window['document']]
    require(len(commits) == 1 and inside(window, commits[0]) and commits[0]['seq'] > response['seq'],
            'replacement document was not committed to the intended iframe')
    require(window['final_loader'] == replacement['loaderId'],
            'committed iframe loader differs from the replacement loader')
    return dict(cancelled_request=cancelled, cancellation=aborted, replacement_request=replacement,
                replacement_response=response, replacement_finished=finished[0], frame_commit=commits[0])


def account(pages, journeys, playwright_replacements):
    """Account for every observed failure and correlate it with Playwright.

    ``pages`` holds one dict per recorded page (``events`` and ``windows``),
    ``journeys`` the completed journeys and ``playwright_replacements`` the
    replacements classified by the unchanged Playwright evidence.
    """
    searched = [key(j) for j in journeys if j.get('search')]
    completed = set(searched)
    require(len(completed) == len(searched), 'duplicate completed searched journey')
    pairs, observed, recorded = [], 0, set()
    for page in pages:
        events = page['events']
        require([e['seq'] for e in events] == list(range(len(events))), 'raw CDP observations are not contiguous')
        for window in page['windows']:
            require(bounded(window, len(events)), 'invalid Back action observation window: ' +
                    json.dumps({name: window.get(name) for name in ('start', 'stop')}, sort_keys=True))
        ordered = sorted(page['windows'], key=lambda w: w['start'])
        for left, right in zip(ordered, ordered[1:]):
            require(left['stop'] <= right['start'], 'overlapping Back actions')
        for event in (e for e in events if e['kind'] == 'failed'):
            observed += 1
            require(any(inside(w, event) for w in ordered),
                    'request failure outside a recorded Back action: '+json.dumps(event, sort_keys=True))
        for window in ordered:
            require(key(window) in completed, 'Back action does not belong to a completed searched journey')
            require(key(window) not in recorded, 'duplicate Back action for one completed searched journey')
            recorded.add(key(window))
            pair = classify(events, window)
            require(bool(pair) == bool(window['playwright_aborted']),
                    'Playwright and CDP disagree about a cancellation')
            if pair:
                require(window['playwright_aborted'] == 1 and window['playwright_completed_in_frame'] >= 1,
                        'Playwright did not observe the same single cancellation and completion')
                pairs.append(dict({name: window[name] for name in (*KEY, 'document', 'iframe', 'top_frame',
                                                                       'final_loader', 'start', 'stop')}, **pair))
    require(len({key(p) for p in pairs}) == len(pairs) == observed, 'not every observed cancellation is accounted for')
    expected = {key(r) for r in playwright_replacements}
    require(len(expected) == len(playwright_replacements) and expected == {key(p) for p in pairs},
            'Playwright replacement summaries differ from the CDP pair ledger')
    require(recorded == completed, 'not every completed searched journey has a recorded Back action')
    return dict(back_actions=len(recorded), observed_failures=observed, correlated_cancellations=len(pairs),
                unmatched_failures=0, pairs=pairs)


class Recorder:
    """Observation-only CDP event recorder for one Playwright page."""

    def __init__(self, context, page):
        self.cdp = context.new_cdp_session(page)
        self.events, self.windows, self.current, self.documents = [], [], None, set()
        handlers = {
            'Network.requestWillBeSent': self.request,
            'Network.responseReceived': self.response,
            'Network.loadingFinished': self.finished,
            'Network.loadingFailed': self.failed,
            'Page.frameNavigated': self.frame,
        }
        for name, handler in handlers.items():
            self.cdp.on(name, handler)
        self.cdp.send('Network.enable')
        self.cdp.send('Page.enable')

    def add(self, kind, values):
        self.events.append(dict(kind=kind, seq=len(self.events), **values))

    @staticmethod
    def pick(values, *names):
        return {name: values[name] for name in names if name in values}

    def request(self, event):
        if event.get('type') == 'Document':
            self.documents.add(event['requestId'])
            self.add('request', dict(self.pick(event, 'type', 'requestId', 'loaderId', 'frameId'),
                                     **self.pick(event['request'], 'url', 'method')))

    def response(self, event):
        if event.get('type') == 'Document':
            self.add('response', dict(self.pick(event, 'type', 'requestId', 'loaderId', 'frameId'),
                                      **self.pick(event['response'], 'url', 'status')))

    def finished(self, event):
        if event['requestId'] in self.documents:
            self.add('finished', self.pick(event, 'requestId'))

    def failed(self, event):
        self.add('failed', self.pick(event, 'requestId', 'type', 'errorText', 'canceled'))

    def frame(self, event):
        self.add('frame', self.pick(event['frame'], 'id', 'parentId', 'name', 'url', 'loaderId', 'urlFragment'))

    def begin(self, journey, width, theme, javascript, url, bookmark):
        require(self.current is None, 'overlapping Back actions')
        self.current = dict(anchor=journey['anchor'], width=width, theme=theme, javascript=javascript,
                            document=document(url), bookmark=bookmark, start=len(self.events))

    def end(self, frame, aborted, completed, expected):
        require(self.current is not None, 'Back action was not started')
        tree = self.cdp.send('Page.getFrameTree')['frameTree']
        top = tree['frame']
        children = [child['frame'] for child in tree.get('childFrames', []) if child['frame'].get('name') == FRAME]
        require(len(children) == 1 and children[0].get('parentId') == top['id'] and frame.name == FRAME,
                f'restored page does not have exactly one {FRAME} iframe')
        child, = children
        self.windows.append(dict(self.current, expected=expected, top_frame=top['id'],
                                 top_url=top['url']+top.get('urlFragment', ''), iframe=child['id'],
                                 final_loader=child['loaderId'], restored=child['url']+child.get('urlFragment', ''),
                                 playwright_url=frame.url, playwright_aborted=len(aborted),
                                 playwright_completed_in_frame=sum(r.frame is frame for r in completed),
                                 stop=len(self.events)))
        self.current = None

    def record(self):
        require(self.current is None, 'unterminated Back action')
        return dict(events=self.events, windows=self.windows)