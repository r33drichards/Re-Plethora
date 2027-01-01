#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$PWD/deps/harbor/bin:$PATH" PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TACT_THREADS=1
mkdir -p deps/v26-cache
python -B -m turtlebench.v26.language "$@"
python -B -m turtlebench.v26.development "$@"
python -B -m turtlebench.v26.measure 23
for v in {26..33};do
  python -B -m turtlebench.v26.fit "$v"
  python -B -m turtlebench.v26.measure "$v"
done
python -B -m turtlebench.v26.select 33 "$@"
