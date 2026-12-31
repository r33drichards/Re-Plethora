#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$PWD/deps/harbor/bin:$PATH"
export PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
python -B -m turtlebench.v9.language "$@"
python -B -m turtlebench.v9.development "$@"
python -B -m turtlebench.v9.fit
python -B -m turtlebench.v9.select "$@"
