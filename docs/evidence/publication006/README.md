# PUBLICATION-006 evidence

- `opencl.json`: independent native inventory, source/search coverage, omission
  ledger and publication hashes. The normal and optimized runs matched.
- `browser/browser.json`: Chromium route and line checks for desktop/mobile,
  light/dark, native navigation with JavaScript disabled, and offline source.
  The same directory contains the 16 screenshots from the successful run.

Inputs: OpenCL Ada `610728ca84865e96f92fa5420e7414cd34aecffd`, tree
`b8807d02127f6c72e5adf111c29d42036ee45ef4`; GNATdoc 26.0.0; enhancer
release baseline `9dbc8bc91a0f916d033c62a5f2e106bf44036e2a`, tree
`75b4918e6a66670fd7ce1181ed208ca6f93043b9`. The official wheel and release
archive matched their published SHA-256 checksums.

The released wheel rejected both the minimal fixture and the complete OpenCL
site during inventory, dry-run and enhancement (exit 2). The official pin
script rejected the same input at reconciliation (exit 1), without writing an
output pin. Verification rejected the absent publication manifest (exit 2).
The native trees were unchanged. The flat control passed all five commands.

See [the qualification procedure and coverage summary](../../nested-generic-packages.md).