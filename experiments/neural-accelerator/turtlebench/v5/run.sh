#!/usr/bin/env bash
# One normal-tick world for the beacon sites and three 5 ms worlds.
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ $# -lt 1 || $# -gt 2 || ! "$1" =~ ^[A-Za-z0-9_-]{1,42}$ || ( $# -eq 2 && "$2" != --active ) ]]; then
  echo "Usage: bash turtlebench/v5/run.sh RUN_ID [--active]" >&2
  exit 2
fi
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1 HARBOR_DISABLE_TELEMETRY=1
base=$1
mode=${2:-}
launcher=turtlebench/mc_harbor/run.sh
[[ ! -e "turtlebench/v5/results/$base" ]] || { echo "Choose a new run ID" >&2; exit 1; }
for i in {0..3}; do
  root="$PWD/deps/mc-harbor-$base-$i"
  if [[ -e "$root-aborted" || -e "$root/jobs" || -e "$root/matched.json" || -e "$root/progress.jsonl" ]]; then
    echo "Runtime already used: $root" >&2
    exit 1
  fi
  if [[ $mode == --active ]]; then
    [[ -f "$root/run.log" ]] || { echo "Expected an active world at $root" >&2; exit 1; }
    if grep -q 'Game test server shutting down' "$root/run.log"; then
      echo "World $i has already stopped" >&2
      exit 1
    fi
  elif [[ -e "$root" ]]; then
    echo "Choose a fresh runtime: $root" >&2
    exit 1
  fi
done

python -B - <<'PY'
from turtlebench.v5.jobs import HERE, PROFILES, specifications
from turtlebench.mc_harbor.v4 import read
from turtlebench.generalization.live.task import deployment
print("World counts", [len(s["cases"]) for s in specifications()])
sha = deployment(PROFILES)[PROFILES["v5"]]
if sha != read(HERE / "training.json")["checkpoint_sha256"]:
    raise ValueError("Training record and checkpoint disagree")
print("Checkpoint", sha, flush=True)
PY

run_world() (
  set -euo pipefail
  local i=$1 name=$base-$1 server="" tick=5 status=0
  export TB_MC_ROOT="$PWD/deps/mc-harbor-$name"
  if [[ "$i" == 0 ]]; then tick=""; fi
  if [[ "$2" != --active ]]; then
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
    [[ -f "$TB_MC_ROOT/ready" ]] && break
    [[ -z "$server" ]] || kill -0 "$server" 2>/dev/null || exit 1
    sleep 1
  done
  [[ -f "$TB_MC_ROOT/ready" ]] || { echo "Server did not start"; exit 1; }
  if [[ -z "$tick" ]]; then
    [[ ! -e "$TB_MC_ROOT/tick_ms" ]] || { echo "Expected normal ticks"; exit 1; }
  else
    [[ -f "$TB_MC_ROOT/tick_ms" && $(<"$TB_MC_ROOT/tick_ms") == "$tick" ]] || {
      echo "Expected $tick ms ticks"; exit 1
    }
  fi
  python -B -m turtlebench.v5.jobs "$i"
  mkdir -p "$TB_MC_ROOT/ledger"
  harbor run -p "$TB_MC_ROOT/tasks/generalization" -a turtlebench.generalization.live.agent:ValidationAgent \
    -n 1 -o "$TB_MC_ROOT/jobs" --job-name generalization || status=$?
  trap - EXIT
  finish_world
  for attempt in {1..450}; do
    grep -q 'Game test server shutting down' "$TB_MC_ROOT/run.log" && break
    sleep 1
  done
  grep -q 'Game test server shutting down' "$TB_MC_ROOT/run.log"
  if (( status != 0 )); then exit "$status"; fi
  # A failed trial can still have a successful Harbor CLI exit code.
  python -B - "$TB_MC_ROOT/jobs/generalization/result.json" <<'PY'
import json, sys
with open(sys.argv[1]) as stream:
    job = json.load(stream)
ok = job["stats"]["n_completed_trials"] == job["n_total_trials"] == 1
sys.exit(0 if ok and not job["stats"]["n_errored_trials"] else 1)
PY
  echo "GameTest $i stopped"
)

run_batch() (
  set -euo pipefail
  local i=$1 root="$PWD/deps/mc-harbor-$base-$1" log="deps/$base-$1.harbor.log"
  run_world "$i" "$mode" >"$log" 2>&1 &
  if wait "$!"; then exit 0; fi
  # Never rerun a graded failure. Keep an exceptional attempt in its entirety
  # and launch exactly one replacement of that whole world from scratch.
  python -B - "$root" <<'PY'
import sys
from pathlib import Path
from turtlebench.v5.collect import failed_attempt
print("Retrying complete world", sys.argv[1], failed_attempt(Path(sys.argv[1])))
PY
  [[ ! -e "$root-aborted" ]] || exit 1
  mv -- "$root" "$root-aborted"
  mv -- "$log" "$root-aborted/launcher.log"
  run_world "$i" fresh >"$log" 2>&1
)

pids=()
for i in {0..3}; do
  # Avoid four concurrent JVM or Harbor cold starts on a four-core host.
  if [[ "$i" != 0 ]]; then sleep 32; fi
  run_batch "$i" &
  pids+=("$!")
done
result=0
for pid in "${pids[@]}"; do wait "$pid" || result=1; done
[[ "$result" == 0 ]] || { echo "Inspect deps/$base-*.harbor.log" >&2; exit 1; }
python -B -m turtlebench.v5.collect "$base" --archive
python -B -m turtlebench.v5.collect "$base" --replay
