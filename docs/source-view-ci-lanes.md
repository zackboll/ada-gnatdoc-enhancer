# Source-view CI lanes (GNATDOC-CI-001)

The `source-view-browser` qualification used to run every gate in one job. Its
gates now run as parallel lanes of the `source-view-lane` matrix job.
`source-view-browser` remains the check name and is the aggregate: it passes
only on one complete, successful set of lanes for the exact source commit.
Measured timings belong to the pull request, not to this file.

## Dependency graph

```text
source-view-lane (matrix, no dependencies between lanes)
  release-return     frozen v0.1.10 source-return publication and journeys
  candidate-return   candidate source-return publication and journeys
  body-navigation    v0.1.7/v0.1.8 parity and body navigation
  release-view       frozen v0.1.9, then frozen v0.1.10 source views
  historical-view    v0.1.7-era, then v0.1.8-era retained source views
  candidate-view     candidate source view
  body               BODY-004A -> 004B -> 004C -> 005 (frozen, candidate) -> 006
  compiler           expression controls, language modes, renamings, expression
                     compatibility, source-view security and mutation tests
        |
        v
source-view-browser  aggregate, always runs
```

The body lane is sequential because its steps consume earlier results: 004B and
004C use the environment that 004A builds, 004C uses the 004B worktree, and
both BODY-005 gates use the 004C environment. No other gate reads another
gate's output. Each one writes to its own `$RUNNER_TEMP` directory.

## Setup

Every lane is a fresh runner that repeats the complete original setup: the
exact checkout, the SHA-256-checked official wheels, one virtual environment
per wheel, and the frozen worktrees by full commit. Nothing is cached or passed
between lanes, so no lane can receive a stale or altered input. Setup took one
to one and a half minutes in the former job, too little to justify a shared
artifact and the extra trust it would need.

Every lane also installs GNAT. Some compiler tests skip themselves without it,
and a skip would look like a pass.

## What the aggregate requires

`scripts/source_view_ci.py` is the shell of every setup and qualification step.
It runs the step with `bash -e`, as the default shell did, and records the
SHA-256 of the step text and its exit status. After the last step, also in a
failed lane, `seal` copies the evidence and writes a manifest.

`aggregate` rejects the run unless all of these hold:

* the matrix result is `success`, not `failure`, `cancelled` or `skipped`;
* exactly the eight expected lane artifacts exist;
* every manifest names its lane, this workflow run, and the commit and tree
  that the aggregate itself checked out, with no modified tracked file;
* the recorded steps are exactly the pinned ones, in order, all with status 0;
* the evidence file names match the pinned count and SHA-256 of their list, and
  every file matches its recorded digest;
* every JSON file parses and is not empty, and every PNG has a PNG signature.

The accepted evidence is retained as `source-view-qualification`, with the same
paths as before plus `lanes/<lane>.json`. The lane artifacts are retained too,
so a failed run stays inspectable.

`tests/test_ci_source_view_lanes.py` holds the rejection controls and checks
that the workflow's lanes and step texts equal the pins.

## Changing a gate

Edit the step in `.github/workflows/ci.yml` and its digest in
`scripts/source_view_ci.py`. The test fails until both agree. If the evidence
files change, update the lane's file patterns, count and name digest as well;
the aggregate reports the count it found.
