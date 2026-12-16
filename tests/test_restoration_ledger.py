"""Positive and mandatory rejection controls for restoration correlation."""
from copy import deepcopy
import importlib
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1]/'scripts'), *sys.path]):
    ledger = importlib.import_module('restoration_ledger')

DOCUMENT = 'http://127.0.0.1:1/candidate/api/native.html'
ANCHOR = 'a'*64
BOOKMARK = 'http://127.0.0.1:1/candidate/api/index.html#?declaration='+ANCHOR


class Frame:
    name = 'document-content'
    url = DOCUMENT+'#'+ANCHOR


def events():
    rows = [dict(kind='request', requestId='P', type='Document', method='GET', url=BOOKMARK.split('#')[0],
                 frameId='top', loaderId='earlier'),
            dict(kind='request', requestId='A', type='Document', method='GET', url=DOCUMENT,
                 frameId='child', loaderId='old'),
            dict(kind='failed', requestId='A', type='Document', errorText='net::ERR_ABORTED', canceled=True),
            dict(kind='request', requestId='B', type='Document', method='GET', url=DOCUMENT,
                 frameId='child', loaderId='new'),
            dict(kind='response', requestId='B', type='Document', status=200, url=DOCUMENT,
                 frameId='child', loaderId='new'),
            dict(kind='frame', id='child', parentId='top', name='document-content', url=DOCUMENT, loaderId='new',
                 urlFragment='#'+ANCHOR),
            dict(kind='finished', requestId='B'),
            dict(kind='request', requestId='F', type='Document', method='GET', url=DOCUMENT+'2',
                 frameId='top', loaderId='forward')]
    return [dict(e, seq=i) for i, e in enumerate(rows)]


def window(**changes):
    return dict(dict(anchor=ANCHOR, width=390, theme='dark', javascript=True, document=DOCUMENT, bookmark=BOOKMARK,
                     start=1, stop=7, expected=DOCUMENT+'#'+ANCHOR, restored=DOCUMENT+'#'+ANCHOR,
                     playwright_url=DOCUMENT+'#'+ANCHOR, top_frame='top', top_url=BOOKMARK, iframe='child',
                     final_loader='new', playwright_aborted=1, playwright_completed_in_frame=1), **changes)


JOURNEY = dict(anchor=ANCHOR, width=390, theme='dark', javascript=True, search=True)
SUMMARY = dict(anchor=ANCHOR, width=390, theme='dark', javascript=True, url=DOCUMENT, error='net::ERR_ABORTED')


class RestorationLedgerTests(unittest.TestCase):
    def setUp(self):
        self.events, self.window = events(), window()

    def classify(self):
        return ledger.classify(self.events, self.window)

    def reject(self, message):
        with self.assertRaisesRegex(ledger.RestorationError, message):
            self.classify()

    def account(self, **kwargs):
        args = dict(pages=[dict(events=self.events, windows=[self.window])], journeys=[JOURNEY],
                    playwright_replacements=[SUMMARY])
        args.update(kwargs)
        return ledger.account(**args)

    def test_positive_same_frame_replacement(self):
        pair = self.classify()
        self.assertEqual((pair['cancelled_request']['requestId'], pair['replacement_request']['requestId']), ('A', 'B'))
        self.assertEqual((pair['cancelled_request']['loaderId'], pair['frame_commit']['loaderId']), ('old', 'new'))
        result = self.account()
        self.assertEqual((result['observed_failures'], result['correlated_cancellations'], result['unmatched_failures']),
                         (1, 1, 0))

    def test_positive_zero_cancellations(self):
        self.events = [e for e in self.events if e.get('requestId') != 'A']
        self.events = [dict(e, seq=i) for i, e in enumerate(self.events)]
        self.window = window(stop=5, playwright_aborted=0)
        self.assertIsNone(self.classify())
        result = self.account(playwright_replacements=[])
        self.assertEqual((result['observed_failures'], result['correlated_cancellations']), (0, 0))

    def test_positive_later_journey_revisits_same_document(self):
        # Authentic campaigns load the same native page again after Forward; that is not evidence here.
        for offset, (kind, extra) in enumerate((('request', dict(method='GET')), ('response', dict(status=200)))):
            self.events.append(dict(kind=kind, requestId='L', type='Document', url=DOCUMENT, frameId='child',
                                    loaderId='later', seq=len(self.events), **extra))
        self.assertEqual(self.classify()['replacement_request']['requestId'], 'B')

    def test_rejects_ambiguous_replacements_in_back_action(self):
        self.events.insert(6, dict(self.events[4], requestId='C', loaderId='newer'))
        self.events.insert(6, dict(self.events[3], requestId='C', loaderId='newer'))
        self.events = [dict(e, seq=i) for i, e in enumerate(self.events)]
        self.window['stop'] = 9
        self.reject('missing or ambiguous replacement response')

    def test_rejects_incorrect_cancelled_request_frame(self):
        self.events[1]['frameId'] = 'other'
        self.reject('cancelled request is not in the intended document-content iframe')

    def test_rejects_missing_replacement_completion(self):
        del self.events[6]
        self.reject('did not complete')

    def test_rejects_failed_replacement_response(self):
        self.events[4]['status'] = 404
        self.reject('not successful')

    def test_rejects_multiple_unmatched_aborts(self):
        self.events.insert(3, dict(self.events[2], requestId='C', seq=None))
        self.events = [dict(e, seq=i) for i, e in enumerate(self.events)]
        self.window = window(stop=8)
        self.reject('multiple unmatched')

    def test_rejects_incorrect_replacement_frame(self):
        self.events[4]['frameId'] = 'other'
        self.reject('replacement is not in the intended document-content iframe')

    def test_rejects_incorrect_committed_loader(self):
        self.events[5]['loaderId'] = 'other'
        self.reject('not committed')

    def test_rejects_committed_loader_differs_from_final_iframe(self):
        self.window['final_loader'] = 'other'
        self.reject('committed iframe loader differs')

    def test_rejects_incorrect_restored_anchor(self):
        self.window['restored'] = DOCUMENT+'#'+'b'*64
        self.reject('exact expected declaration anchor')

    def test_rejects_incorrect_playwright_anchor(self):
        self.window['playwright_url'] = DOCUMENT
        self.reject('exact expected declaration anchor')

    def test_rejects_replacement_outside_back_action(self):
        self.window['stop'] = 4
        self.reject('outside the corresponding Back action')

    def test_rejects_shared_loader(self):
        self.events[3]['loaderId'] = self.events[4]['loaderId'] = self.events[5]['loaderId'] = 'old'
        self.window['final_loader'] = 'old'
        self.reject('not distinct')

    def test_rejects_wrong_document(self):
        self.events[1]['url'] = DOCUMENT+'?other'
        self.reject('expected native document')

    def test_rejects_non_cancellation_failure(self):
        self.events[2]['errorText'] = 'net::ERR_FAILED'
        self.reject('not a cancelled document navigation')

    def test_rejects_failure_outside_any_back_action(self):
        self.events.append(dict(kind='failed', requestId='F', type='Document', errorText='net::ERR_ABORTED',
                                canceled=True, seq=len(self.events)))
        with self.assertRaisesRegex(ledger.RestorationError, 'outside a recorded Back action'):
            self.account()

    def test_rejects_back_action_without_completed_journey(self):
        with self.assertRaisesRegex(ledger.RestorationError, 'completed searched journey'):
            self.account(journeys=[dict(JOURNEY, search=False)])

    def test_rejects_playwright_cdp_disagreement(self):
        self.window['playwright_aborted'] = 0
        with self.assertRaisesRegex(ledger.RestorationError, 'disagree'):
            self.account()
        self.window = window()
        with self.assertRaisesRegex(ledger.RestorationError, 'replacement summaries differ'):
            self.account(playwright_replacements=[])

    def test_rejects_overlapping_back_actions(self):
        second = deepcopy(self.window)
        second.update(start=3, width=1280)
        with self.assertRaisesRegex(ledger.RestorationError, 'overlapping'):
            self.account(pages=[dict(events=self.events, windows=[self.window, second])])


def quiet():
    """A cancellation-free page: the same raw events without the aborted request."""
    rows = [e for e in events() if e.get('requestId') != 'A']
    return [dict(e, seq=i) for i, e in enumerate(rows)]


OTHER = dict(JOURNEY, width=1280)


class BackActionCorrespondenceTests(unittest.TestCase):
    """Exactly one valid Back-action window for every completed searched journey."""

    def setUp(self):
        self.events = quiet()

    def account(self, pages, journeys):
        return ledger.account(pages, journeys, [])

    def reject(self, message, pages, journeys):
        with self.assertRaisesRegex(ledger.RestorationError, message):
            self.account(pages, journeys)

    def test_positive_one_window_per_journey_across_pages(self):
        other = window(width=1280, start=0, stop=5, playwright_aborted=0)
        result = self.account([dict(events=self.events, windows=[window(stop=5, playwright_aborted=0)]),
                               dict(events=quiet(), windows=[other])], [JOURNEY, OTHER])
        self.assertEqual((result['back_actions'], result['observed_failures'], result['correlated_cancellations'],
                          result['unmatched_failures']), (2, 0, 0, 0))

    def test_rejects_duplicate_windows_concealing_missing_journey(self):
        # Independent review: two disjoint, cancellation-free windows for one completed journey
        # must not stand in for the missing window of another completed journey.
        first, second = (window(start=start, stop=stop, playwright_aborted=0) for start, stop in ((0, 2), (2, 5)))
        self.reject('duplicate Back action', [dict(events=self.events, windows=[first, second])], [JOURNEY, OTHER])

    def test_rejects_duplicate_windows_on_different_pages(self):
        pages = [dict(events=self.events, windows=[window(stop=5, playwright_aborted=0)]),
                 dict(events=quiet(), windows=[window(start=0, stop=5, playwright_aborted=0)])]
        self.reject('duplicate Back action', pages, [JOURNEY, OTHER])

    def test_rejects_missing_journey_window(self):
        pages = [dict(events=self.events, windows=[window(stop=5, playwright_aborted=0)])]
        self.reject('not every completed searched journey has a recorded Back action', pages, [JOURNEY, OTHER])

    def test_rejects_page_without_any_window(self):
        self.reject('not every completed searched journey has a recorded Back action',
                    [dict(events=self.events, windows=[])], [JOURNEY])

    def test_rejects_duplicate_completed_journey(self):
        pages = [dict(events=self.events, windows=[window(stop=5, playwright_aborted=0)])]
        self.reject('duplicate completed searched journey', pages, [JOURNEY, dict(JOURNEY)])

    def test_rejects_invalid_window_boundaries(self):
        length = len(self.events)
        for start, stop in ((3, 3), (4, 2), (-1, 2), (0, length+1), (length, length+1), (None, 2), (0, None),
                            (1.0, 5), (True, 5), ('1', 5)):
            with self.subTest(start=start, stop=stop):
                pages = [dict(events=self.events, windows=[window(start=start, stop=stop, playwright_aborted=0)])]
                self.reject('invalid Back action observation window', pages, [JOURNEY])

    def test_rejects_window_without_boundaries(self):
        bare = window(playwright_aborted=0)
        del bare['start'], bare['stop']
        self.reject('invalid Back action observation window', [dict(events=self.events, windows=[bare])], [JOURNEY])


if __name__ == '__main__':
    unittest.main()