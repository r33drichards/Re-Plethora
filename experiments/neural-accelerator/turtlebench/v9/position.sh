#!/usr/bin/env bash
# One fresh 5 ms GameTest using the primary Order fixtures. No edits to the primary deployment.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TACT_THREADS=1 HARBOR_DISABLE_TELEMETRY=1
name=${TB_RUN_ID:-v9position}
primary=${TB_PRIMARY:-v9live}
[[ "$name" =~ ^[A-Za-z0-9_-]{1,42}$ && ! -e turtlebench/v9/results/$name ]]
server=turtlebench/mc_harbor/run.sh
export TB_MC_ROOT="$PWD/deps/mc-harbor-$name-1"
if [[ ${1:-} != --active ]]; then
  [[ ! -e "$TB_MC_ROOT" ]]
  TB_MC_TICK_MS=5 bash "$server" "$name-1" start &
  pid=$!
fi
for t in {1..600}; do [[ ! -f "$TB_MC_ROOT/ready" ]] || break; sleep 1; done
[[ -f "$TB_MC_ROOT/ready" && ! -e "$TB_MC_ROOT/jobs" && ! -e "$TB_MC_ROOT/spec.json" ]]
trap 'bash "$server" "$name-1" stop' EXIT
[[ $(<"$TB_MC_ROOT/tick_ms") == 5 ]]
python -B -m turtlebench.v9.position "$name" --prepare
mkdir -p "$TB_MC_ROOT/ledger"
harbor run -p "$TB_MC_ROOT/tasks/generalization" -a turtlebench.v9.position:PositionAgent \
    -n 1 -o "$TB_MC_ROOT/jobs" --job-name generalization
trap - EXIT
bash "$server" "$name-1" stop
if [[ -n ${pid:-} ]]; then wait "$pid"; fi
for t in {1..300}; do grep -q 'Game test server shutting down' "$TB_MC_ROOT/run.log" && break; sleep 1; done
if [[ -f turtlebench/v9/results/$primary/order/v9/combined.json ]]; then
  python -B -m turtlebench.v9.position "$name" --primary "$primary" --archive
  python -B -m turtlebench.v9.position "$name" --primary "$primary"
else
  python -B -m turtlebench.v9.position "$name" --check-world
  echo "After the primary archive exists, run python -B -m turtlebench.v9.position $name --primary $primary --archive"
fi
