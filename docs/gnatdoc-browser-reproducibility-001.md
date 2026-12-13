# GNATDOC-BROWSER-001: Independent Chromium capture qualification

The historical presentation gate accepts **exact PNG byte equality** from two
independent renders. A different PNG encoding also fails. Decoded RGBA deltas
are evidence, not a tolerance, and negative controls must change actual pixels.
No captures are picked or retried to obtain a passing comparison.

## Historical evidence

| Event | Evidence |
| --- | --- |
| PR #40, mobile dark / JS on, eight pixels | [push run 48192273843](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/48192273843); latest attempt passed |
| PR #41, mobile dark / JS on, eight pixels | [push run 48208781466](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/48208781466); latest attempt passed |
| Research main after #42 (`3824e89075919b7e88ce8ce86e7b573fbad337fb`) | [attempt 1](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/49011083820/attempts/1) failed; [attempt 2](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/49011083820/attempts/2) passed 24/24 |
| PR #43 R1 | Local replay reproduced the light-theme failure; retained separate passing captures and both hosted attempts |
| PR #44 (`58295d74be8c92dfbeae5bdeed3ce52a5afa77cd`) | [PR](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/49059647538) and [push](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/49059644993) passed 24/24 each, but [independent closure](https://github.com/zackboll/ada-gnatdoc-enhancer/pull/44#issuecomment-7676733270) records another local 13-pixel mismatch |

The attempt-1 examples ZIP (artifact `16634085726`, SHA-256
`4d1f02a10dc6d0b8fbc9a4132b8966d4049aa977d12c01d7dbf54d83d2a32163`)
contains original PNGs and the complete input manifests. Attempt 2's examples
ZIP is `16642162242`, SHA-256
`cfcc0a9d5c9028ce36d8dd171ee294846f6d2045273f3646ff4417f81fd4d834`.
The 390 × 900 attempt-1 PNGs differ at 13 pixels, maximum absolute RGBA
`2/2/2/0`, half-open bounds `[356,359) × [86,115)`. The locally measured
search input lies at x=16..359, y=84.71875..116.09375, with a 4.8px radius.

Read-only local evidence remains in
`/home/zboll/gnatdoc-body-004a.Hj2fcn/r1` (attempt ZIPs, logs, `SHA256SUMS`,
`R1.md`, `screenshot.json`, `layout.json`, `examples/`, `capture-control/`)
and `/home/zboll/gnatdoc-body-004b-evidence.CiHxco` (`browser/`,
`git-and-official-authority.txt`, `SHA256SUMS`). The PR #44 local PNG digests
are `bb558e8115738f76ede4931240e0cf20cf1b8d366a3d555e4b2c1a2cfeb88db4` and
`17036537f7a041144face4fafd12c5c9e1ea55bb5610aad0f62404050aaeda58`.
The PR #43 qualification exception does not apply here.

## Reproduction and findings

The focused experiment verified all 209 files per side against the archived
official comparison: the SHA-256 of the compact sorted path/digest map is
`3907fa14d13a407128bebe5f7172cd0ff4f47b28dcdee9f2e0a37ba8f82741b6`
for baseline and `ebc2ef63bb4a0ddc7f8dc78e49074e3c73ffea1949b3bae82f30c3d66182c29b`
for candidate. Only `api/presentation.json` differs. Copies are verified
before use. The fixed diagnostic sequence is 42 mobile/API/JS-on pairs:
three processes, both themes, both actual-side orders, same URL in independent
pages with shared or fresh contexts, and separately served directory copies.

| Procedure / browser change | Unequal PNG pairs |
| --- | ---: |
| Historical timing / defaults | 3/42 |
| Explicit readiness / defaults | 4/42 |
| Historical timing / existing CDP screenshot surface | 2/42 |
| Explicit readiness / existing CDP screenshot surface | 2/42 |
| Explicit readiness / disable GPU rasterization | 3/42 |
| Explicit readiness / disable GPU | 1/42 |
| Explicit readiness / one raster thread | 1/42 |
| Explicit readiness / all compositor stages before draw | 2/42 |
| Explicit readiness / full Chromium headless | 7/42 |
| Explicit readiness / disable Skia runtime opts | 0/42 |
| Historical timing / disable partial raster | 0/42 |
| Explicit readiness / disable partial raster | 0/42 |

Disabling threaded compositing was also explored; it prevented foreground
animation-frame readiness in this setup and is not a viable configuration.
The original, uninstrumented 24-pair script happened to pass in a separate
fixed run. The instrumented historical path reproduced both prior signatures:
two dark 8-pixel mismatches (including **same URL**, fresh contexts) and one
light 13-pixel mismatch from separate copies of the **same publication**. The
light captures have the very same PNG hashes as PR #44's local captures, in
reverse order. The recorded frame readiness, focus, scroll, font selections,
layout and search styles agree for that pair apart from directory URLs. PNG
encoding alone, different publication bytes, and hardware GPU rasterization
are not necessary for the failure. Readiness alone does not eliminate it.

`--disable-partial-raster` is the narrow raster-path change selected for
qualification. Both timing variants passed the fixed controlled sequence
under this flag, while both default-raster timing variants showed the artifact.
The observations implicate Chromium's raster path but do not identify the
precise Chromium/Skia operation, invalidation or tile history responsible.
Results under alternate flags are diagnostic, not fallback configurations.

## Capture contract

Before: a new page in a reused interactive context, `networkidle`, `load` in
the current list of frames, then a fixed 250 ms. Network silence and elapsed
time did not require the final routed frame or verify equivalent paint state.

After: a separate headless browser for historical images, with partial raster
disabled on both sides. Each side uses a fresh context/page, 1× device scale,
the original viewport/theme/JS settings, a foreground page, HTTP 200, bounded
load and routed-frame checks, and immediate state evidence. JS-on capture also
requires visible, complete, font-loaded frames and stable state across two
foreground animation frames per sample. There is one 10 s deadline shared by
the navigation, readiness waits and screenshot; the layout sampling loop is
finite. JS-off documents stay JS-off; synchronous automation inspection does
not enable document scripts or wait on a document animation/font promise.
No CSS, scroll positions, focus target, DOM presentation, or rendered region
is altered to force equality. The original viewport PNG, disabled animations
and hidden caret are retained. Interactive checks keep the default launch.

The harness fails on external or failed requests, HTTP errors, runtime errors,
readiness errors, missing or inconsistent evidence, reordered or duplicate
capture identities, and changed PNGs. State evidence includes frame URLs,
visual viewport, scroll, visibility, focus, fonts, animations, and fractional
layout geometry around the search control. Each unequal pair has both
originals, SHA-256s, decoded sizes, pixel count, RGBA maxima, half-open bounds,
and a magenta difference mask. A mask is never an input to the pass decision.

## Qualification and limits

The frozen qualification plan schedules 134 comparisons in six new browser
processes. Local Debian 13.8 (Linux `6.12.121+deb13-amd64`, x86_64, Python
3.13.5, Playwright 1.64.0, headless Chromium 156.0.8078.4) passed 134/134:
30/30 light and 30/30 dark actual mobile pairs, half each order per theme;
18/18 same-URL/copy controls; 24/24 in each of two separately started full
matrices; and 8/8 deliberately unequal rendered controls. The main static
example command separately passed 24 interactive cases and 24/24 legacy PNG
pairs under `python -O`, with no unexpected requests or runtime errors.

| Disposable API index mutation | Light differing pixels | Dark differing pixels |
| --- | ---: | ---: |
| 4.8 → 5px right-corner radius | 26 | 26 |
| Right border color | 75 | 75 |
| Input width, −3px | 140 | 140 |
| Visible search label text | 1,200 | 1,207 |

The radius change was confined to `[354,359) × [85,116)` in both themes,
overlapping the failed historical region. All controls were rejected by
exact comparison; the campaign requires this rejection. The focused local
campaign took about 52 seconds alongside other qualification. CI runs it in
the existing `examples-browser` job and uploads all pairs and records even on
failure, without adding a tenth job.

The historical hosted image was Ubuntu 24.04 (`ubuntu24/20261129.29` in
attempt 1), not Debian. The historical Playwright and Chromium versions match
the local reproduction, but historical hosted font and compositor traces
were unavailable. Local CDP reported software compositing/rasterization with
ANGLE/SwiftShader information. New environment records include real executable
SHA-256 and process command line, OS/kernel, font file hashes and selected
fonts, browser launch parameters, process roles and the available GPU/Skia
information. Consult the exact-HEAD Actions artifacts for new hosted outcomes
and environment; historical passes are not a substitute for those outcomes.
Finite qualification is not a guarantee across future Chromium builds or OS
images. The diagnostics rely on Linux `/proc` and fontconfig on these runners.

## Reproduction commands

Install `playwright==1.64.0` and `Pillow==11.1.0` in a test environment and
run `python -m playwright install chromium`. Use the workspace produced by
the **Official byte parity and opt-in source/native qualification** CI step,
or locally the archived
`/home/zboll/gnatdoc-body-004a.Hj2fcn/historical-examples-019`.
From the corrective checkout (use a new evidence directory per command):

```sh
export FROZEN=/home/zboll/gnatdoc-body-004a.Hj2fcn/historical-examples-019
export EVIDENCE="$(mktemp -d)"
python scripts/check_browser_reproducibility.py --workspace "$FROZEN" \
  --output "$EVIDENCE/historical" --mode diagnostic --procedure legacy --backend default
python scripts/check_browser_reproducibility.py --workspace "$FROZEN" \
  --output "$EVIDENCE/ready-default" --mode diagnostic --procedure ready --backend default
python -O scripts/check_browser_reproducibility.py --workspace "$FROZEN" \
  --output "$EVIDENCE/qualification" --mode qualification
python -O scripts/check_examples_browser.py --workspace "$FROZEN" --output "$EVIDENCE/static"
GNATDOC_CAPTURE_BROWSER_TESTS=1 python -O -m unittest discover -s tests -p test_browser_capture.py -v
```

## Production and PR #44

Starting main is `662a5787944408d2f447213f1128cb26ee38c448`, tree
`6161a0794e05f7b4d48cc7b4a3ecda61447774d3`, with production `src` tree
`5bb535fd1d717148d27c96244cd0a95dd74cd661`. This change does not modify
production source, release metadata, source fixtures, authority commits or
publication commands. Prior compiler/source-profile evidence remains applicable
for the same inputs and matcher; it is not new authentic compiler evidence.

After independent review and maintainer merge only, refresh main and merge
the corrective ancestry into PR #44 without rewriting history. Verify the
combined tree and unchanged E1/E2/E8 runtime identities, run corrected
local capture and feature journeys, require all nine hosted jobs on the new
exact HEAD, inspect its actual PNG and negative-control evidence, and request
final independent review. Neither this correction nor an older hosted pass
converts the previous PR #44 local failure into a pass.