#!/usr/bin/env bash
# Four controllers, one fresh CC turtle per instruction and controller.
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ $# -lt 1 || $# -gt 2 || ! "$1" =~ ^[A-Za-z0-9_-]{1,42}$ ||
      ( $# -eq 2 && "$2" != --active && "$2" != --resume ) ]]; then
  echo "Usage: bash turtlebench/contrast/run.sh RUN_ID [--active|--resume]" >&2
  exit 2
fi
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1 HARBOR_DISABLE_TELEMETRY=1
base=$1
mode=${2:-}
launcher=turtlebench/mc_harbor/run.sh
limit=${TB_MAX_WORLDS:-3}
[[ $mode == --active ]] && limit=5
[[ $limit =~ ^[1-5]$ ]] || { echo "Use TB_MAX_WORLDS from 1 to 5" >&2; exit 2; }
[[ ! -e "turtlebench/contrast/results/$base" ]] || { echo "Choose a new run ID"; exit 1; }
python -B -c 'from turtlebench.contrast.jobs import specifications; print([len(t["cases"]) for t in specifications()])'

valid_job() {
  python -B - "$1/jobs/generalization/result.json" <<'PY'
import json, sys
with open(sys.argv[1]) as stream:
    job = json.load(stream)
ok = job["stats"]["n_completed_trials"] == job["n_total_trials"] == 1
sys.exit(0 if ok and not job["stats"]["n_errored_trials"] else 1)
PY
}

pending=()
for i in {0..4}; do
  root="$PWD/deps/mc-harbor-$base-$i"
  if [[ $mode == --resume && -e "$root" ]]; then
    # Only restart a failed batch after it has fully stopped. Keep the original
    # trial, ledger and logs for diagnosis. Never cherry-pick individual cases.
    grep -q 'Game test server shutting down' "$root/run.log" || {
      echo "World $i did not stop cleanly. Check $root/run.log" >&2; exit 1
    }
    if valid_job "$root"; then continue; fi
    [[ -f "$root/jobs/generalization/result.json" ]] || exit 1
  elif [[ $mode == --active ]]; then
    [[ -f "$root/ready" && ! -e "$root/jobs" && ! -e "$root/matched.json" ]] || {
      echo "Expected a ready, unused world at $root" >&2; exit 1
    }
  elif [[ -e "$root" ]]; then
    echo "Runtime already used: $root" >&2
    exit 1
  fi
  pending+=("$i")
done

run_world() (
  set -euo pipefail
  local i=$1 name=$base-$1 server="" tick=5
  export TB_MC_ROOT="$PWD/deps/mc-harbor-$name"
  if [[ "$i" == 0 ]]; then tick=""; fi
  if [[ "$mode" != --active ]]; then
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
    [[ -e "$TB_MC_ROOT/ready" ]] && break
    [[ -z "$server" ]] || kill -0 "$server" 2>/dev/null || exit 1
    sleep 1
  done
  [[ -f "$TB_MC_ROOT/ready" ]] || { echo "Server did not start"; exit 1; }
  python -B -m turtlebench.contrast.jobs "$i"
  mkdir -p "$TB_MC_ROOT/ledger"
  harbor run -p "$TB_MC_ROOT/tasks/generalization" -a turtlebench.contrast.agent:ContrastAgent \
    -n 1 -o "$TB_MC_ROOT/jobs" --job-name generalization
  trap - EXIT
  finish_world
  for attempt in {1..450}; do
    grep -q 'Game test server shutting down' "$TB_MC_ROOT/run.log" && break
    sleep 1
  done
  valid_job "$TB_MC_ROOT"
  echo "GameTest $i stopped"
)
pids=()
result=0
for i in "${pending[@]}"; do
  if (( ${#pids[@]} >= limit )); then
    wait "${pids[0]}" || result=1
    pids=("${pids[@]:1}")
  fi
  root="$PWD/deps/mc-harbor-$base-$i"
  log="deps/$base-$i.harbor.log"
  if [[ $mode == --resume && -e "$root" ]]; then
    backup="$root-aborted-$(date +%s)"
    [[ ! -e "$backup" ]] || exit 1
    mv "$root" "$backup"
    if [[ -f "$log" ]]; then mv "$log" "$backup/launcher.log"; fi
  fi
  run_world "$i" >"$log" 2>&1 &
  pids+=("$!")
done
for pid in "${pids[@]}"; do wait "$pid" || result=1; done
[[ "$result" == 0 ]] || { echo "Inspect deps/$base-*.harbor.log before using --resume" >&2; exit 1; }
python -B -m turtlebench.contrast.collect "$base" --archive
python -B -m turtlebench.contrast.collect "$base" --replay
python -B -m turtlebench.contrast.compare "$base"
python -B -m turtlebench.contrast.sensitivity "$base"
python -B -m turtlebench.contrast.coverage "$base"
python -B -m turtlebench.contrast.review "$base"
