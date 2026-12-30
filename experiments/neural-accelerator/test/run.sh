#!/usr/bin/env bash
# Recreate inputs and run both standalone Cobalt benchmarks. Use Node 22+,
# npm, Python 3.10+ with NumPy, Git, curl and a JDK 21 (JAVA_HOME or deps/jdk).
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p upstream deps floppy/test test/results
pinned_checkout() {
    local repo="$1" tree="upstream/$2" rev="$3"
    if [[ ! -d "$tree" ]]; then
        git clone --no-checkout "https://github.com/$repo" "$tree"
        git -C "$tree" checkout --detach "$rev"
    fi
    if [[ "$(git -C "$tree" rev-parse HEAD)" != "$rev" ]] || ! git -C "$tree" diff --quiet HEAD; then
        echo "Expected a clean $tree checkout at $rev" >&2
        exit 1
    fi
}
pinned_checkout Glimmer-X/TACT-tiny-function-calling-model TACT 194f93902d60180a5ff8990407bc165dcbac7a5b
pinned_checkout r33drichards/wasmcraft wasmcraft bebb0f7c2d13ed9ed2f14bd0efd3484180d5aad9
pinned_checkout r33drichards/crabcraft crabcraft 0eab7959f8a9b42cd7134a7372b16d356a0b9fe1
if [[ ! -f deps/cc.jar ]]; then
    curl --fail --location --retry 3 -o deps/cc.jar \
      https://cdn.modrinth.com/data/gu7yAYhd/versions/zHGrlWIc/cc-tweaked-1.21.1-fabric-1.123.0.jar
fi
echo '2a8e789b9ea6950d51bbeba88553ddf2de47f9e7c1a783b8d489334975f490f3  deps/cc.jar' | sha256sum --check -
python3 test/package_model.py
python3 test/prepare.py | tee test/results/inputs.txt
node test/reference.mjs
bash test/wasm.sh
if [[ "${1:-}" != "--prepare-only" ]]; then
    bash test/cobalt.sh bench
    bash test/cobalt.sh baselines | tee test/results/cobalt/baselines.log
    python3 test/verify.py | tee test/results/cobalt/summary.json
fi
