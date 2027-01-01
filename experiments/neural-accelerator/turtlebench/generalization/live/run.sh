#!/usr/bin/env bash
# Launch one accelerated server for paired correctness trials. No timing comparison.
set -euo pipefail
cd "$(dirname "$0")/../../.."
if [[ $# -lt 1 || ! "$1" =~ ^[A-Za-z0-9_-]{1,40}$ ]]; then
  echo "Usage: bash turtlebench/generalization/live/run.sh RUN_ID [--supplement] [--active]" >&2
  exit 2
fi
name=$1
shift
spec=job.json
active=0
for flag in "$@"; do
  case "$flag" in
    --supplement) spec=supplement.json ;;
    --active) active=1 ;;
    *) echo "Unknown option $flag" >&2; exit 2 ;;
  esac
done
server_id="pilot-$name"
here=turtlebench/generalization/live
runner=turtlebench/mc_harbor/run.sh
export TB_MC_ROOT="$PWD/deps/mc-harbor-$server_id"
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TACT_THREADS=1 HARBOR_DISABLE_TELEMETRY=1
if [[ -e "$here/results/$name" || -e "$TB_MC_ROOT/jobs" ||
      ( $active == 0 && -e "$TB_MC_ROOT" ) ]]; then
  echo 'Choose a new run ID' >&2
  exit 1
fi
server=""
if [[ $active == 0 ]]; then
  TB_MC_TICK_MS=5 bash "$runner" "$server_id" start &
  server=$!
fi
close_server() {
  if [[ -e "$TB_MC_ROOT/ready" ]]; then
    bash "$runner" "$server_id" stop
  elif [[ -n "$server" ]] && kill -0 "$server" 2>/dev/null; then
    kill -TERM "$server" 2>/dev/null || true
  fi
  if [[ -n "$server" ]]; then wait "$server"; fi
}
trap close_server EXIT
for attempt in {1..600}; do
  [[ -e "$TB_MC_ROOT/ready" ]] && break
  if [[ -n "$server" ]] && ! kill -0 "$server" 2>/dev/null; then break; fi
  sleep 1
done
[[ -e "$TB_MC_ROOT/ready" && $(cat "$TB_MC_ROOT/tick_ms") == 5 ]]
python -B -m turtlebench.generalization.live.task "$here/$spec"
harbor run -p "$TB_MC_ROOT/tasks/generalization" -a turtlebench.generalization.live.agent:ValidationAgent \
  -n 1 -o "$TB_MC_ROOT/jobs" --job-name generalization
trap - EXIT
close_server
for attempt in {1..240}; do
  grep -q 'Game test server shutting down' "$TB_MC_ROOT/run.log" && break
  sleep 1
done
python -B -m turtlebench.generalization.live.collect "$name" --archive
python -B -m turtlebench.generalization.live.collect "$name" --replay
