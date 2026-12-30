#!/usr/bin/env bash
# Matched JSON evaluations use exactly the same GameTest observer as V4.
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ $# -lt 1 || $# -gt 2 || ! "$1" =~ ^[A-Za-z0-9_-]{1,46}$ || ( $# -eq 2 && "$2" != "--active" ) ]]; then
  echo "Usage: bash turtlebench/json_harbor/run.sh RUN_ID [--active]" >&2
  exit 2
fi
base=$1
active=${2:-}
export PATH="$PWD/deps/harbor/bin:$PATH"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TACT_THREADS=1 HARBOR_DISABLE_TELEMETRY=1
runner=turtlebench/mc_harbor/run.sh
for name in "$base" "$base-1" "$base-2"; do
  root="deps/mc-harbor-$name"
  if [[ -e "turtlebench/json_harbor/results/$name" || -e "$root/jobs" || -e "$root/progress.jsonl" || ( -z "$active" && -e "$root" ) ]]; then
    echo "Run exists. Choose a new run ID." >&2
    exit 1
  fi
done

run_trial() {
  local suite=$1
  python -B -m turtlebench.json_harbor.build "$suite"
  harbor run -p "$TB_MC_ROOT/tasks/$suite" -a turtlebench.json_harbor.agent:JsonAgent \
    -n 1 -o "$TB_MC_ROOT/jobs" --job-name "$suite" >"$TB_MC_ROOT/$suite.log" 2>&1
  tail -24 "$TB_MC_ROOT/$suite.log"
  grep -q '"n_completed_trials": 1' "$TB_MC_ROOT/jobs/$suite/result.json"
}

run_server() (
  set -euo pipefail
  local index=$1 name=$2 tick=$3 server=''
  export TB_MC_ROOT="$PWD/deps/mc-harbor-$name"
  if [[ -z "$active" ]]; then
    TB_MC_TICK_MS="$tick" bash "$runner" "$name" start &
    server=$!
  fi
  close_server() {
    if [[ -f "$TB_MC_ROOT/ready" ]]; then
      bash "$runner" "$name" stop
    elif [[ -n "$server" ]] && kill -0 "$server" 2>/dev/null; then
      # Only the child we started if initialization failed or was interrupted.
      kill -TERM "$server" 2>/dev/null || true
    fi
    if [[ -n "$server" ]]; then wait "$server"; fi
  }
  trap close_server EXIT
  for attempt in {1..600}; do
    [[ -f "$TB_MC_ROOT/ready" ]] && break
    if [[ -n "$server" ]] && ! kill -0 "$server" 2>/dev/null; then break; fi
    sleep 1
  done
  [[ -f "$TB_MC_ROOT/ready" ]] || { echo "GameTest did not start. See $TB_MC_ROOT/run.log" >&2; exit 1; }
  if [[ $index == 0 ]]; then
    run_trial build-json
    run_trial control-json
  else
    run_trial "json-$index"
  fi
  trap - EXIT
  close_server
  for attempt in {1..240}; do
    grep -q 'Game test server shutting down' "$TB_MC_ROOT/run.log" && break
    sleep 1
  done
  python -B -m turtlebench.json_harbor.collect "$base" --collect "$index"
)
run_server 0 "$base" "" & build=$!
run_server 1 "$base-1" 5 & first=$!
run_server 2 "$base-2" 5 & second=$!
result=0
for pid in "$build" "$first" "$second"; do wait "$pid" || result=1; done
[[ $result == 0 ]] || exit "$result"
python -B -m turtlebench.json_harbor.collect "$base"
python -B -m turtlebench.json_harbor.collect "$base" --check
