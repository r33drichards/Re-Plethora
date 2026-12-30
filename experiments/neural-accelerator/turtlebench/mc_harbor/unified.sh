#!/usr/bin/env bash
# V4 only. The goal and current observation are the two policy inputs in every trial.
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ $# -ne 1 || ! "$1" =~ ^[A-Za-z0-9_-]{1,46}$ ]]; then
  echo "Usage: bash turtlebench/mc_harbor/unified.sh RUN_ID" >&2
  exit 2
fi
export PATH="$PWD/deps/harbor/bin:$PATH"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TACT_THREADS=1
base=$1
runner=turtlebench/mc_harbor/run.sh
for name in "$base" "$base-1" "$base-2"; do
  if [[ -e "deps/mc-harbor-$name" || -e "turtlebench/mc_harbor/results/$name" ]]; then
    echo "Run '$name' exists. Specify a new run ID." >&2
    exit 1
  fi
done
python -B -c 'from turtlebench.mc_harbor.v4 import suites,sources; print(sources()); print([len(x[0]) for x in suites().values()])'

run_v4_server() (
  set -euo pipefail
  local index=$1 name=$2 tick=$3
  local runtime="deps/mc-harbor-$name"
  TB_MC_TICK_MS="$tick" bash "$runner" "$name" start &
  server=$!
  close_v4_server() {
    if [[ -f "$runtime/ready" ]]; then
      bash "$runner" "$name" stop
    elif kill -0 "$server" 2>/dev/null; then
      # Startup failed or was interrupted. Stop only this launcher's child.
      kill -TERM "$server" 2>/dev/null || true
    fi
    wait "$server"
  }
  trap close_v4_server EXIT
  for attempt in {1..600}; do
    [[ -f "$runtime/ready" ]] && break
    kill -0 "$server" 2>/dev/null || break
    sleep 1
  done
  [[ -e "$runtime/ready" ]] || { echo "GameTest failed to start. See $runtime/run.log" >&2; exit 1; }
  if [[ $index == 0 ]]; then
    bash "$runner" "$name" build-v4
    touch "$runtime/build-finished"
    bash "$runner" "$name" control-v4
  else
    # The held-out construction is always the first physical evaluation.
    for attempt in {1..3600}; do
      [[ -f "deps/mc-harbor-$base/build-finished" ]] && break
      [[ ! -e "deps/mc-harbor-$base/build-failed" ]] || exit 1
      sleep 1
    done
    [[ -e "deps/mc-harbor-$base/build-finished" ]] || exit 1
    bash "$runner" "$name" "general-$index"
  fi
  trap - EXIT
  close_v4_server
  python -B -m turtlebench.mc_harbor.v4 "$base" --collect "$index"
)

run_v4_server 0 "$base" "" & build=$!
run_v4_server 1 "$base-1" 5 & one=$!
run_v4_server 2 "$base-2" 5 & two=$!
result=0
if ! wait "$build"; then
  touch "deps/mc-harbor-$base/build-failed"
  result=1
fi
wait "$one" || result=1
wait "$two" || result=1
[[ $result == 0 ]] || exit "$result"
python -B -m turtlebench.mc_harbor.v4 "$base"
python -B -m turtlebench.mc_harbor.v4 "$base" --check --replay
