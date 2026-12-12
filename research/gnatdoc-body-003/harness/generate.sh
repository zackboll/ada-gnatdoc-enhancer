#!/usr/bin/env bash
set -euo pipefail
W="${BODY003_WORKSPACE:?}"
export PATH="$HOME/.local/share/alire/toolchains/gnat_native_16.1.0_9f74f58a/bin:$HOME/.local/share/alire/toolchains/gprbuild_26.0.1_e3f27f25/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
unset PYTHONPATH PYTHONHOME
m="$HOME/git/ams-gra-mel-bridge"; rev=e108396b95d3d8515618fd34087cb31632f47a70
[[ $(git -C "$m" rev-parse "$rev^{tree}") = 6c2f9dcff1ee1cbb22827cc8644b9854ac7cb027 ]]
rm -rf "$W/mel"; mkdir -p "$W/mel"
PYTHONPATH="$W/auditors" "$W/official-env/bin/python" - "$m" "$rev" "$W/mel" "$HOME/.local/share/alire/releases/gnatdoc_bin_26.0.0_a3a91ecf" <<'PY'
from pathlib import Path
import sys, source_epoch as e
repo, commit, work, prefix = sys.argv[1:]
p = Path(work)
print(e.generate(Path(repo), commit, p/'source', e.toolchain(Path(prefix)), p/'native.log', native_only=True)[0])
PY
