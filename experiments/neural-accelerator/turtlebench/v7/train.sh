#!/usr/bin/env bash
# Regenerate and compare the released V7 endpoint from the pinned V6 checkpoint.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$PWD/deps/harbor/bin:$PATH" PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
mode=check
if [[ ${1:-} == --freeze ]]; then
  mode=freeze
elif [[ ${1:-} != "" && ${1:-} != --check ]]; then
  echo 'Use --check (default) or --freeze in a fresh directory.' >&2
  exit 2
fi
python -B -m turtlebench.v5.prepare
python -B -m turtlebench.v6.prepare
python -B -m turtlebench.v7.data --check
python -B -m turtlebench.v7.prepare legacy rules encode
pids=()
python -B -m turtlebench.v7.select v6 &
pids+=("$!")
for seed in 7101 7102 7103; do
  (
    python -B -m turtlebench.v7.train "$seed"
    python -B -m turtlebench.v7.grpo "$seed"
    python -B -m turtlebench.v7.select "$seed"
  ) &
  pids+=("$!")
done
for pid in "${pids[@]}"; do wait "$pid"; done
python -B -m turtlebench.v7.select "$mode"
