#!/usr/bin/env bash
# One fresh 5 ms GameTest using the primary Spatial fixtures. No edits to the primary deployment.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TACT_THREADS=1 HARBOR_DISABLE_TELEMETRY=1
name=${TB_RUN_ID:-v10totals}
primary=${TB_PRIMARY:-v10live}
[[ "$name" =~ ^[A-Za-z0-9_-]{1,42}$ && ! -e turtlebench/v10/results/$name ]]
server=turtlebench/mc_harbor/run.sh
export TB_MC_ROOT="$PWD/deps/mc-harbor-$name-4"
if [[ ${1:-} != --active ]]; then
  [[ ! -e "$TB_MC_ROOT" ]]
  TB_RUN_ID="$name" bash turtlebench/v10/run.sh --prewarm 4 &
  pid=$!
fi
for t in {1..600}; do
  [[ ! -f "$TB_MC_ROOT/ready" ]] || break
  [[ -z ${pid:-} ]] || kill -0 "$pid" 2>/dev/null || exit 1
  sleep 1
done
[[ -f "$TB_MC_ROOT/ready" && ! -e "$TB_MC_ROOT/jobs" && ! -e "$TB_MC_ROOT/spec.json" ]]
trap 'bash "$server" "$name-4" stop' EXIT
[[ $(<"$TB_MC_ROOT/tick_ms") == 5 ]]
python -B -m turtlebench.v10.totals "$name" --prepare
mkdir -p "$TB_MC_ROOT/ledger"
harbor run -p "$TB_MC_ROOT/tasks/generalization" -a turtlebench.v10.totals:TotalsAgent \
    -n 1 -o "$TB_MC_ROOT/jobs" --job-name generalization
trap - EXIT
bash "$server" "$name-4" stop
if [[ -n ${pid:-} ]]; then wait "$pid"; fi
for t in {1..300}; do grep -q 'Game test server shutting down' "$TB_MC_ROOT/run.log" && break; sleep 1; done
if [[ -f turtlebench/v10/results/$primary/spatial/v10/combined.json ]]; then
  python -B -m turtlebench.v10.totals "$name" --primary "$primary" --archive
  python -B -m turtlebench.v10.totals "$name" --primary "$primary"
else
  python -B -m turtlebench.v10.totals "$name" --check-world
  echo "After the primary archive exists, run python -B -m turtlebench.v10.totals $name --primary $primary --archive"
fi
