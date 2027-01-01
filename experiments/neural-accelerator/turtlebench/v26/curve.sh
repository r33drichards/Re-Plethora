#!/usr/bin/env bash
# Two fresh GameTest worlds for the optional post-freeze curve. No primary
# results are loaded here. Compare only after the primary archive is ready.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TACT_THREADS=1 HARBOR_DISABLE_TELEMETRY=1
name=${TB_RUN_ID:-v26curve}
[[ "$name" =~ ^[A-Za-z0-9_-]{1,42}$ && ! -e turtlebench/v26/results/$name ]]
server=turtlebench/mc_harbor/run.sh
for i in 5 6; do
  [[ ! -e "deps/mc-harbor-$name-$i" && ! -e "deps/$name-$i.harbor.log" ]]
done
python -B -c 'from turtlebench.v26.curve import component; component(5); component(6)'

run_world() (
  set -euo pipefail
  local i=$1
  export TB_MC_ROOT="$PWD/deps/mc-harbor-$name-$i"
  TB_RUN_ID="$name" bash turtlebench/v26/run.sh --prewarm "$i" &
  local pid=$!
  for t in {1..900}; do
    [[ ! -f "$TB_MC_ROOT/ready" ]] || break
    kill -0 "$pid" 2>/dev/null || exit 1
    sleep 1
  done
  [[ -f "$TB_MC_ROOT/ready" && ! -e "$TB_MC_ROOT/jobs" && ! -e "$TB_MC_ROOT/spec.json" ]]
  trap 'bash "$server" "$name-$i" stop' EXIT
  [[ $(<"$TB_MC_ROOT/tick_ms") == 5 ]]
  python -B -m turtlebench.v26.curve "$name" --prepare "$i"
  mkdir -p "$TB_MC_ROOT/ledger"
  harbor run -p "$TB_MC_ROOT/tasks/generalization" -a turtlebench.v26.curve:CurveAgent \
    -n 1 -o "$TB_MC_ROOT/jobs" --job-name generalization
  trap - EXIT
  bash "$server" "$name-$i" stop
  wait "$pid"
  python -B -m turtlebench.v26.curve "$name" --verify "$i"
  echo "GameTest $i stopped and validated"
)

run_world 5 >"deps/$name-5.harbor.log" 2>&1 &
first=$!
sleep 12
run_world 6 >"deps/$name-6.harbor.log" 2>&1 &
second=$!
status=0
wait "$first" || status=1
wait "$second" || status=1
[[ "$status" == 0 ]] || { echo "Inspect deps/$name-*.harbor.log" >&2; exit 1; }
python -B -m turtlebench.v26.curve "$name" --archive
python -B -m turtlebench.v26.curve "$name" --replay
echo "When the primary archive exists, run python -B -m turtlebench.v26.curve $name --compare"
