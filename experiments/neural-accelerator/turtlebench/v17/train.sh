#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$PWD/deps/harbor/bin:$PATH" PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TACT_THREADS=1
mkdir -p deps/v17-cache
python -B -m turtlebench.v17.language "$@"
python -B -m turtlebench.v17.development "$@"
python -B -m turtlebench.v17.measure 14
for v in {17..25};do
  python -B -m turtlebench.v17.fit "$v"
  python -B -m turtlebench.v17.measure "$v"
done
python -B -m turtlebench.v17.select 25 "$@"
