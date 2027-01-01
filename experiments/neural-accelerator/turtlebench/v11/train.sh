#!/usr/bin/env bash
# Rerun all recorded fits and confirm the stopping point.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$PWD/deps/harbor/bin:$PATH" PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
mkdir -p deps/v11-cache
for step in language development curriculum; do
  python -B -m "turtlebench.v11.$step" "$@"
done
python -B -m turtlebench.v11.measure 10
for v in {11..16}; do
  python -B -m turtlebench.v11.fit "$v"
  python -B -m turtlebench.v11.measure "$v"
done
python -B -m turtlebench.v11.select 16 "$@"
