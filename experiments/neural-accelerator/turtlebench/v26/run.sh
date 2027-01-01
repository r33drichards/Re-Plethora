#!/usr/bin/env bash
# From neural-accelerator/, start all worlds with bash turtlebench/v26/run.sh,
# or first start servers (without opening the benchmark) using --prewarm.
# Dispatch subsets of prewarmed worlds with e.g. --active 1 2 in another shell.
# After ALL worlds stop, run python -B -m turtlebench.v26.collect v26live --archive
# followed by python -B -m turtlebench.v26.collect v26live --replay.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1 HARBOR_DISABLE_TELEMETRY=1
base=${TB_RUN_ID:-v26live}
mode=fresh
case ${1:-} in
  --active) mode=active; shift ;;
  --prewarm) mode=warm; shift ;;
esac
if [[ $# == 0 ]]; then set -- 1 2 3 4 5 6 0; fi
launcher=turtlebench/mc_harbor/run.sh
[[ "$base" =~ ^[A-Za-z0-9_-]{1,42}$ && ! -e "turtlebench/v26/results/$base" ]] || {
  echo "Choose a new TB_RUN_ID" >&2; exit 1
}
seen=
for i in "$@"; do
  if [[ ! "$i" =~ ^[0-6]$ || "$seen" == *"$i"* ]]; then
    echo "Usage: bash turtlebench/v26/run.sh [--active|--prewarm] [WORLD ...] (worlds 0 to 6)" >&2
    exit 2
  fi
  seen=$seen$i
  root="$PWD/deps/mc-harbor-$base-$i"
  if [[ -e "$root/jobs" || -e "$root/spec.json" || -e "$root/progress.jsonl" ]]; then
    echo "Runtime already used: $root" >&2
    exit 1
  fi
  if [[ $mode == active ]]; then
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
# Give each server a private tree, sharing only the immutable jars from
# the local Fabric cache. The standard launcher sees a populated libraries/.
prepare_runtime() {
  local root="$PWD/deps/mc-harbor-$1"
  mkdir "$root"
  python -B - "$root" <<'PYTHON'
from pathlib import Path
import shutil
import sys

root = Path(sys.argv[1])
cache = Path.cwd() / "server"
for name in (".fabric", "libraries", "versions", "server.jar"):
    part = cache / name
    if not part.exists():
        raise FileNotFoundError(part)
    for src in part.rglob("*") if part.is_dir() else (part,):
        if src.is_file():
            dst = root / src.relative_to(cache)
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.suffix == ".jar":
                dst.symlink_to(src)
            else:
                shutil.copy2(src, dst)
PYTHON
}
if [[ $mode == warm ]]; then
  pids=()
  for i in "$@"; do
    if (( ${#pids[@]} )); then sleep 12; fi
    tick=5
    if [[ $i == 0 ]]; then tick=""; fi
    prepare_runtime "$base-$i"
    TB_MC_TICK_MS="$tick" bash "$launcher" "$base-$i" start &
    pids+=("$!")
    echo "Warming world $i (PID $!)"
  done
  echo "All worlds launched. Dispatch with TB_RUN_ID=$base bash turtlebench/v26/run.sh --active $*"
  status=0
  for pid in "${pids[@]}"; do wait "$pid" || status=1; done
  exit "$status"
fi

python -B - "$@" <<'PY'
import sys
from turtlebench.v26.jobs import deployment, specifications
jobs = specifications(any(int(arg) == 6 for arg in sys.argv[1:]))
for i in map(int, sys.argv[1:]):
    spec = jobs[i]
    deployment(spec["weights"], i == 6)
    print("World", i, spec["profiles"], len(spec["cases"]), "cases", flush=True)
PY

run_world() (
  set -euo pipefail
  local i=$1 name=$base-$1 server="" tick=5 status=0
  export TB_MC_ROOT="$PWD/deps/mc-harbor-$name"
  if [[ "$i" == 0 ]]; then tick=""; fi
  if [[ "$mode" == fresh ]]; then
    prepare_runtime "$name"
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
  python -B -m turtlebench.v26.jobs "$i"
  mkdir -p "$TB_MC_ROOT/ledger"
  harbor run -p "$TB_MC_ROOT/tasks/generalization" -a turtlebench.v26.live:LiveAgent \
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
  # Reject a contaminated world as a whole, even if Harbor counted the trial as completed.
  python -B -m turtlebench.v26.collect "$base" --check-world "$i"
  echo "GameTest $i stopped and validated"
)

pids=()
for i in "$@"; do
  if [[ ${#pids[@]} != 0 && $mode == fresh ]]; then sleep 12; fi
  run_world "$i" >"deps/$base-$i.harbor.log" 2>&1 &
  pids+=("$!")
done
result=0
for pid in "${pids[@]}"; do wait "$pid" || result=1; done
[[ "$result" == 0 ]] || { echo "Inspect deps/$base-*.harbor.log" >&2; exit 1; }
echo "Worlds $* complete. Archive only after all seven have finished."
