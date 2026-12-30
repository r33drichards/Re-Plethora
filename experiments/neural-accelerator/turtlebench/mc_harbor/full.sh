#!/usr/bin/env bash
# One normal-speed GameTest and two separate coverage-only servers.
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ $# -ne 1 || ! "$1" =~ ^[A-Za-z0-9_-]{1,46}$ ]]; then
  echo "Usage: bash turtlebench/mc_harbor/full.sh RUN_ID" >&2
  exit 2
fi
runner=turtlebench/mc_harbor/run.sh
for name in "$1" "$1-1" "$1-2"; do
  if [[ -e "deps/mc-harbor-$name" || -e "turtlebench/mc_harbor/results/$name" ]]; then
    echo "Run '$name' exists. Specify a new run ID." >&2
    exit 1
  fi
done

run_minecraft_group() (
  set -euo pipefail
  name=$1
  tick=$2
  shift 2
  runtime="deps/mc-harbor-$name"
  echo "Starting $name for $*"
  TB_MC_TICK_MS="$tick" bash "$runner" "$name" start &
  server=$!
  close_minecraft_group() {
    if [[ -f "$runtime/ready" ]]; then
      bash "$runner" "$name" stop
    elif kill -0 "$server" 2>/dev/null; then
      # Only the child we just launched, and only if startup failed or timed out.
      kill -TERM "$server" 2>/dev/null || true
    fi
    wait "$server"
  }
  trap close_minecraft_group EXIT
  for attempt in {1..600}; do
    [[ -f "$runtime/ready" ]] && break
    if ! kill -0 "$server" 2>/dev/null; then break; fi
    sleep 1
  done
  [[ -f "$runtime/ready" ]] || { echo "GameTest startup failed. Inspect $runtime/run.log" >&2; exit 1; }
  for suite; do
    bash "$runner" "$name" "$suite"
  done
  trap - EXIT
  close_minecraft_group
  bash "$runner" "$name" collect
  python3 -B -m turtlebench.mc_harbor.collect --audit "turtlebench/mc_harbor/results/$name"
)

run_minecraft_group "$1" "" construction selected remaining
run_minecraft_group "$1-1" 5 extra1 &
first=$!
run_minecraft_group "$1-2" 5 extra2 &
second=$!
status=0
wait "$first" || status=1
wait "$second" || status=1
exit "$status"
