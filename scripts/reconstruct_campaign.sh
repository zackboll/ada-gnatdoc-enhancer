#!/usr/bin/env bash
# Deterministic reconstruction of the BODY-002..BODY-005 implementation
# navigation qualification inputs from public authorities only.
#
# Usage: scripts/reconstruct_campaign.sh <fresh-evidence-root> [stage...]
# Stages (default: all, in order):
#   authorities  official v0.1.9 wheel and frozen BODY-004A/B/C installs
#   consumers    MEL and OpenCV.Core Git authorities
#   native       GNATdoc 26 native-only export of immutable MEL
#   frozen-b     frozen BODY-004B pinned-MEL and retained replays
#   frozen-c     frozen BODY-004C pinned-MEL and retained replays
#   body005      active BODY-005 pinned-MEL and retained replays
#   audit        independent compiler correspondence audit (BODY-006)
#
# Requirements (verified below): Git, GNAT 16.1.0, GPRbuild 26.0.0,
# GNATdoc 26.0.0 (20260415), Python 3.13 and gh (release download). The
# enhancer itself stays compiler-free at runtime. Nothing is written outside
# the evidence root and no consumer repository is modified.
set -euo pipefail

E=$(realpath -m "${1:?usage: $0 <fresh-evidence-root> [stage...]}"); shift
R=$(git -C "$(dirname "$(realpath "$0")")/.." rev-parse --show-toplevel)
STAGES=("$@"); [[ ${#STAGES[@]} -gt 0 ]] || STAGES=(authorities consumers native frozen-b frozen-c body005 audit)
PY=${PYTHON:-python3.13}
MEL_URL=${MEL_URL:-https://github.com/zackboll/ams-gra-mel-bridge.git}
CORE_URL=${CORE_URL:-https://github.com/zackboll/opencv_core_ada.git}
GNATDOC_PREFIX=${GNATDOC_PREFIX:?set GNATDOC_PREFIX to the GNATdoc 26.0.0 (20260415) installation prefix}

# Immutable authorities. Expected results are historical gates, not baselines.
MEL=e108396b95d3d8515618fd34087cb31632f47a70; MEL_TREE=6c2f9dcff1ee1cbb22827cc8644b9854ac7cb027
V019=39198ef71aa15b1b237c26742cd2bcf98d1ba008; V019_TREE=706f983f337fbb53949f264e2bad897f836d0610
V019_WHEEL=62089381b58853a2737c53ad7c3207bc7b6e0e2ff4f006167faa357250e9d811
A=662a5787944408d2f447213f1128cb26ee38c448; A_TREE=6161a0794e05f7b4d48cc7b4a3ecda61447774d3
B=efbb7cf5f2cc5eda535327968171beb1fb4a4114; B_TREE=12aa9459d18bb030f24832727fec54ae3d7d11f9
C=6b0781e35548fe05b3ca73c923533b8eed578a88; C_TREE=682c2d0c65fcabb8e5ee040476f187b0c2544436
CORE_COMMITS=(cbdea3597c0aad07c394373505710be3e8147c72 c5545eee815431568495c6c76af83df56cf5c3dd)
RETAINED_MEL=(1d7cf8a11ee6fc154fee2b577aa7296b5a1fbd0a 72492c53b0dd4a71d322bcb4b0f45a18b602ca9e)

mkdir -p "$E/logs"
# In-process replay driver: the frozen and active scripts import the enhancer from
# PYTHONPATH and need only the pinned guides extras (authored MEL/Core guides).
RP="$E/replay-env/bin/python"
log() { printf '%s %s\n' "$(date -u +%FT%TZ)" "$*" | tee -a "$E/logs/reconstruct.log"; }
step() {  # step <name> <command...>: exit code and complete output retained
    local name=$1; shift; local status=0
    log "start $name"
    "$@" > "$E/logs/$name.log" 2>&1 || status=$?
    echo "$status" > "$E/logs/$name.rc"
    log "end $name rc=$status"
    [[ $status -eq 0 ]] || { tail -40 "$E/logs/$name.log" >&2; exit "$status"; }
}
tree_of() { git -C "$1" rev-parse "$2^{tree}"; }
first() { "$@" 2>&1 | sed -n 1p || true; }  # first output line; immune to SIGPIPE under pipefail
expect() { [[ "$1" == "$2" ]] || { echo "identity mismatch: $3: $1 != $2" >&2; exit 1; }; }

toolchain() {
    expect "$(first gnatmake --version)" 'GNATMAKE 16.1.0' gnatmake
    expect "$(first gnat --version)" 'GNAT 16.1.0' gnat
    [[ $(first gprbuild --version) == 'GPRBUILD 26.0.0 (2026-04-15)'* ]] || { echo 'unqualified GPRbuild' >&2; exit 1; }
    expect "$(first "$GNATDOC_PREFIX/bin/gnatdoc" --version)" 'GNATdoc 26.0.0 (20260415)' gnatdoc
    { first gnatmake --version; first gprbuild --version; first "$GNATDOC_PREFIX/bin/gnatdoc" --version
      "$PY" --version; git --version; uname -srm; } > "$E/toolchain.txt"
}

authorities() {
    toolchain
    cd "$R"
    for pair in "$V019:$V019_TREE" "$A:$A_TREE" "$B:$B_TREE" "$C:$C_TREE"; do
        expect "$(tree_of "$R" "${pair%%:*}")" "${pair##*:}" "enhancer ${pair%%:*}"
    done
    mkdir -p "$E/release"
    gh release download v0.1.9 --repo zackboll/ada-gnatdoc-enhancer --dir "$E/release" --clobber
    (cd "$E/release" && sha256sum --check --strict SHA256SUMS)
    echo "$V019_WHEEL  $E/release/ada_gnatdoc_enhancer-0.1.9-py3-none-any.whl" | sha256sum --check --strict
    "$PY" -m venv "$E/official"
    "$E/official/bin/python" -m pip install --quiet --no-deps "$E/release/ada_gnatdoc_enhancer-0.1.9-py3-none-any.whl"
    "$E/official/bin/python" -m pip install --quiet markdown-it-py==3.0.0 mdurl==0.1.2
    "$PY" -m venv "$E/replay-env"
    "$RP" -m pip install --quiet markdown-it-py==3.0.0 mdurl==0.1.2
    "$RP" -m pip list --format=freeze > "$E/replay-env.txt"
    for label in a b c; do
        local commit; commit=$(eval echo "\$${label^^}")
        rm -rf "$E/frozen-$label-src"; mkdir -p "$E/frozen-$label-src"
        git -C "$R" archive "$commit" | tar -x -C "$E/frozen-$label-src"
        "$PY" -m venv "$E/frozen-$label-env"
        "$E/frozen-$label-env/bin/python" -m pip install --quiet "$E/frozen-$label-src[guides]"
        git -C "$R" worktree add --force --detach "$E/frozen-$label-git" "$commit" > /dev/null
    done
}

consumers() {
    [[ -d "$E/mel.git" ]] || git clone --quiet --mirror "$MEL_URL" "$E/mel.git"
    [[ -d "$E/core.git" ]] || git clone --quiet --mirror "$CORE_URL" "$E/core.git"
    expect "$(tree_of "$E/mel.git" "$MEL")" "$MEL_TREE" 'immutable MEL'
    for commit in "${RETAINED_MEL[@]}"; do git -C "$E/mel.git" cat-file -e "$commit^{commit}"; done
    for commit in "${CORE_COMMITS[@]}"; do git -C "$E/core.git" cat-file -e "$commit^{commit}"; done
    : > "$E/consumer-trees.txt"
    for commit in "$MEL" "${RETAINED_MEL[@]}"; do echo "mel $commit $(tree_of "$E/mel.git" "$commit")"; done >> "$E/consumer-trees.txt"
    for commit in "${CORE_COMMITS[@]}"; do echo "core $commit $(tree_of "$E/core.git" "$commit")"; done >> "$E/consumer-trees.txt"
}

native() {
    toolchain
    rm -rf "$E/auditors" "$E/export"
    PYTHONPATH="$R/scripts" "$PY" "$R/scripts/prepare_body_profile_mel.py" "$E/mel.git" "$E/auditors"
    # Native-only generation in a fresh export (BODY-003 harness/generate.sh, parameterized).
    PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONPATH="$E/auditors" "$E/official/bin/python" - \
        "$E/mel.git" "$MEL" "$E/export" "$GNATDOC_PREFIX" <<'PY'
from pathlib import Path
import sys
import source_epoch as epoch
repo, commit, work, prefix = sys.argv[1:]
print(epoch.generate(Path(repo), commit, Path(work), epoch.toolchain(Path(prefix)), Path(work).parent/'logs/native-generate.log',
                     native_only=True)[0])
PY
    (cd "$E/export/_site" && find . -type f -print0 | sort -z | xargs -0 sha256sum) > "$E/native-SHA256SUMS"
}

frozen_b() {
    toolchain
    local O=(--official-python "$E/official/bin/python") F=(--frozen-python "$E/frozen-a-env/bin/python")
    for mode in normal optimized; do
        local flags=(); [[ $mode == normal ]] || flags=(-O)
        step "frozen-b-mel-$mode" env PYTHONPATH="$E/frozen-b-git/src" "$RP" "${flags[@]}" \
            "$E/frozen-b-git/scripts/qualify_body_package_mel.py" "${O[@]}" "${F[@]}" --export "$E/export" \
            --pristine "$E/export/_site" --auditor "$E/auditors" --workspace "$E/frozen-b-mel-$mode"
        step "frozen-b-retained-$mode" env PYTHONPATH="$E/frozen-b-git/src" "$RP" "${flags[@]}" \
            "$E/frozen-b-git/scripts/qualify_body_package_retained.py" "${O[@]}" "${F[@]}" \
            --mel-repository "$E/mel.git" --core-repository "$E/core.git" --workspace "$E/frozen-b-retained-$mode"
    done
    cmp "$E"/frozen-b-mel-{normal,optimized}/compiler-ledger.json
    cmp "$E"/frozen-b-mel-{normal,optimized}/body-package-mel.json
}

frozen_c() {
    toolchain
    local I=(--official-python "$E/official/bin/python" --frozen-a-python "$E/frozen-a-env/bin/python"
             --frozen-b-python "$E/frozen-b-env/bin/python")
    for mode in normal optimized; do
        local flags=(); [[ $mode == normal ]] || flags=(-O)
        step "frozen-c-mel-$mode" env PYTHONPATH="$E/frozen-c-git/src" "$RP" "${flags[@]}" \
            "$E/frozen-c-git/scripts/qualify_body_aliased_formals.py" pinned-mel "${I[@]}" \
            --workspace "$E/frozen-c-mel-$mode" --export "$E/export" --historical "$E/frozen-b-mel-$mode" \
            --mel-repository "$E/mel.git"
        step "frozen-c-retained-$mode" env PYTHONPATH="$E/frozen-c-git/src" "$RP" "${flags[@]}" \
            "$E/frozen-c-git/scripts/qualify_body_aliased_formals.py" retained "${I[@]}" \
            --workspace "$E/frozen-c-retained-$mode" --historical "$E/frozen-b-retained-$mode"
    done
    cmp "$E"/frozen-c-mel-{normal,optimized}/qualification.json
}

body005() {
    toolchain
    cd "$R"
    local P=${CANDIDATE_PYTHON:-$RP} C=(--frozen-c-python "$E/frozen-c-env/bin/python")
    for mode in normal optimized; do
        local flags=(); [[ $mode == normal ]] || flags=(-O)
        step "body005-mel-$mode" env PYTHONPATH="$R/src" "$P" "${flags[@]}" scripts/qualify_body_use_visibility.py \
            pinned-mel "${C[@]}" --workspace "$E/body005-mel-$mode" --export "$E/export" \
            --historical "$E/frozen-c-mel-$mode" --historical-b "$E/frozen-b-mel-$mode" --mel-repository "$E/mel.git"
        step "body005-retained-$mode" env PYTHONPATH="$R/src" "$P" "${flags[@]}" scripts/qualify_body_use_visibility.py \
            retained "${C[@]}" --workspace "$E/body005-retained-$mode" --historical "$E/frozen-c-retained-$mode" \
            --historical-b "$E/frozen-b-retained-$mode" --historical-core "$E/frozen-b-retained-$mode"
    done
    cmp "$E"/body005-mel-{normal,optimized}/qualification.json
    cmp "$E"/body005-mel-{normal,optimized}/compiler-ledger.json
    cmp "$E"/body005-retained-{normal,optimized}/qualification.json
}

audit() {
    toolchain
    cd "$R"
    local P=${CANDIDATE_PYTHON:-$RP}
    for mode in normal optimized; do
        local flags=(); [[ $mode == normal ]] || flags=(-O)
        step "audit-$mode" env PYTHONPATH="$R/src:$R/scripts" "$P" "${flags[@]}" \
            scripts/audit_implementation_correspondence.py --mel-repository "$E/mel.git" --native "$E/export/_site" \
            --historical-b "$E/frozen-b-mel-$mode" --historical-c "$E/frozen-c-mel-$mode" \
            --body005 "$E/body005-mel-$mode" --workspace "$E/audit-$mode"
    done
    cmp "$E"/audit-{normal,optimized}/correspondence-ledger.json
}

for stage in "${STAGES[@]}"; do
    case $stage in
        authorities|consumers|native) step "$stage" "$stage";;
        frozen-b) frozen_b;; frozen-c) frozen_c;; body005) body005;; audit) audit;;
        *) echo "unknown stage: $stage" >&2; exit 2;;
    esac
done
(cd "$E" && for f in toolchain.txt consumer-trees.txt native-SHA256SUMS \
        frozen-b-mel-*/{compiler-ledger,body-package-mel,reconciliation}.json frozen-b-retained-*/retained.json \
        frozen-c-mel-*/{qualification,compiler-ledger}.json frozen-c-retained-*/qualification.json \
        body005-mel-*/{qualification,compiler-ledger}.json body005-retained-*/qualification.json \
        audit-*/correspondence-{ledger,summary}.json; do [[ -f $f ]] && sha256sum "$f"; done) > "$E/RECONSTRUCTION-SHA256SUMS"
log "complete: ${STAGES[*]}"