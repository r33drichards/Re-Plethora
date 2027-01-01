#!/usr/bin/env bash
# CPU reproduction of the curriculum, matched capacities and selection procedure.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$PWD/deps/harbor/bin:$PATH" PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
mode=check
if [[ ${1:-} == --freeze ]]; then
  mode=freeze
elif [[ $# != 0 && ${1:-} != --check ]]; then
  echo 'Expected --check or --freeze.' >&2
  exit 2
fi
python -B -m turtlebench.v8.corpus --check
python -B -m turtlebench.v8.prepare
pids=()
for width in 24 64; do
  for seed in 8101 8102; do
    (
      python -B -m turtlebench.v8.train "$width" "$seed"
      python -B -m turtlebench.v8.select screen "$width" "$seed"
    ) &
    pids+=("$!")
  done
done
for pid in "${pids[@]}"; do wait "$pid"; done
python -B -m turtlebench.v8.select "$mode"
