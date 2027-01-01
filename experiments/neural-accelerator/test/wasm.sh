#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
compiler=deps/wabt/node_modules/.bin/wat2wasm
if [[ ! -x "$compiler" ]]; then
  npm install --prefix deps/wabt wabt@1.0.39 --no-fund --no-audit
fi
"$compiler" test/kernel.wat -o deps/kernel.wasm
if [[ "${1:-}" == "--floppy" ]]; then
    mkdir -p floppy/test
    cp upstream/wasmcraft/dist/wasmcraft.lua floppy/test/wasmcraft.lua
    cp upstream/crabcraft/host/runtime.lua floppy/test/runtime.lua
    cp deps/kernel.wasm test/baselines.lua floppy/test/
fi
