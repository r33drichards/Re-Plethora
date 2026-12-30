#!/usr/bin/env bash
# Five independent GameTest worlds. Only the beacon and its language control use normal ticks.
set -euo pipefail
cd "$(dirname "$0")/../../.."
if [[ $# -lt 1 || $# -gt 2 || ! "$1" =~ ^[A-Za-z0-9_-]{1,42}$ || ( $# -eq 2 && "$2" != --active ) ]]; then
  echo "Usage: bash turtlebench/generalization/full/run.sh RUN_ID [--active]" >&2
  exit 2
fi
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1 HARBOR_DISABLE_TELEMETRY=1
base=$1
active=${2:-}
launcher=turtlebench/mc_harbor/run.sh
[[ ! -e "turtlebench/generalization/full/results/$base" ]] || { echo "Choose a new run ID"; exit 1; }
for i in {0..4}; do
  root="$PWD/deps/mc-harbor-$base-$i"
  if [[ -z "$active" && -e "$root" ]] || [[ -e "$root/jobs" || -e "$root/matched.json" ]]; then
    echo "Runtime already used: $root" >&2
    exit 1
  fi
done
python -B -c 'from turtlebench.generalization.full.jobs import specifications; print([len(t["cases"]) for t in specifications()])'
run_world() (
  set -euo pipefail
  local i=$1 name=$base-$1 server="" tick=5
  export TB_MC_ROOT="$PWD/deps/mc-harbor-$name"
  if [[ "$i" == 0 ]]; then tick=""; fi
  if [[ -z "$active" ]]; then
    TB_MC_TICK_MS="$tick" bash "$launcher" "$name" start &
    server=$!
  fi
  finish_world() {
    if [[ -f "$TB_MC_ROOT/ready" ]]; then
      bash "$launcher" "$name" stop
    elif [[ -n "$server" ]] && kill -0 "$server" 2>/dev/null; then
      kill -TERM "$server" 2>/dev/null || true
    fi
    if [[ -n "$server" ]]; then wait "$server"; fi
  }
  trap finish_world EXIT
  for attempt in {1..900}; do
    [[ -e "$TB_MC_ROOT/startup.lua" ]] && break
    sleep 1
  done
  python -B -m turtlebench.generalization.full.jobs "$i"
  # Do not create the ledger directory before launch.sh has checked the fresh world.
  mkdir -p "$TB_MC_ROOT/ledger"
  harbor run -p "$TB_MC_ROOT/tasks/generalization" -a turtlebench.generalization.live.agent:ValidationAgent \
    -n 1 -o "$TB_MC_ROOT/jobs" --job-name generalization
  trap - EXIT
  finish_world
  for attempt in {1..450}; do
    grep -q 'Game test server shutting down' "$TB_MC_ROOT/run.log" && break
    sleep 1
  done
  echo "GameTest $i stopped"
)
pids=()
for i in {0..4}; do
  run_world "$i" >"deps/$base-$i.harbor.log" 2>&1 &
  pids+=("$!")
done
result=0
for pid in "${pids[@]}"; do wait "$pid" || result=1; done
[[ "$result" == 0 ]] || { echo "Inspect deps/$base-*.harbor.log" >&2; exit 1; }
python -B -m turtlebench.generalization.full.collect "$base" --archive
python -B -m turtlebench.generalization.full.collect "$base" --replay
python -B -m turtlebench.generalization.full.compare "$base"
python -B -m turtlebench.generalization.full.review "$base"
