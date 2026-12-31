#!/usr/bin/env bash
# Regenerate the training and screening artifacts. Never replace an existing freeze.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH"
export PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
if [[ ! -f deps/v8-cache/training.npz ]]; then
    python -B -m turtlebench.v8.prepare
fi
python -B -m turtlebench.lab.language
python -B -m turtlebench.lab.development
python -B -m turtlebench.lab.motor
python -B -m turtlebench.lab.search "$@"
