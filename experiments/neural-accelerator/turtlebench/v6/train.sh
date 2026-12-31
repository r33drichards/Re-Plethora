#!/usr/bin/env bash
# CPU-only reproduction in a separate checkout with the upstream TACT weights.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$PWD/deps/harbor/bin:$PATH" PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
mode=(--check)
if [[ ${1:-} == --freeze ]]; then
  mode=(--freeze)
elif [[ ${1:-} != "" && ${1:-} != --check ]]; then
  echo 'Use --check (default) or --freeze in a fresh directory.' >&2
  exit 2
fi
python -B -m turtlebench.v5.prepare
python -B -m turtlebench.v6.prepare
python -B -m turtlebench.v6.train --validation
pids=()
for seed in 6101 6102 6103; do
  (
    python -B -m turtlebench.v6.train --seed "$seed"
    python -B -m turtlebench.v6.select --seed "$seed"
    python -B -m turtlebench.v6.select --controls --seed "$seed"
  ) &
  pids+=("$!")
done
for pid in "${pids[@]}"; do wait "$pid"; done
python -B -m turtlebench.v6.select --controls "${mode[@]}"
