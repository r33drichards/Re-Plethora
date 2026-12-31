#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TACT_THREADS=1 HARBOR_DISABLE_TELEMETRY=1
name=${TB_RUN_ID:-labcross}
[[ "$name" =~ ^[A-Za-z0-9_-]{1,42}$ ]]
server=turtlebench/mc_harbor/run.sh
export TB_MC_ROOT="$PWD/deps/mc-harbor-$name-3"
if [[ ${1:-} != --active ]]; then
  [[ ! -e "$TB_MC_ROOT" ]]
  TB_MC_TICK_MS=5 bash "$server" "$name-3" start &
  pid=$!
fi
for t in {1..600};do [[ ! -f "$TB_MC_ROOT/ready" ]] || break; sleep 1;done
[[ -e "$TB_MC_ROOT/ready" && ! -e "$TB_MC_ROOT/jobs" ]]
trap 'bash "$server" "$name-3" stop' EXIT
python -B -m turtlebench.lab.factor "$name" --prepare
mkdir -p "$TB_MC_ROOT/ledger"
harbor run -p "$TB_MC_ROOT/tasks/generalization" -a turtlebench.lab.factor:CrossAgent \
    -n 1 -o "$TB_MC_ROOT/jobs" --job-name generalization
trap - EXIT
bash "$server" "$name-3" stop
if [[ -n ${pid:-} ]];then wait "$pid";fi
for t in {1..300};do grep -q 'Game test server shutting down' "$TB_MC_ROOT/run.log" && break; sleep 1;done
python -B -m turtlebench.lab.factor "$name" --archive
python -B -m turtlebench.lab.factor "$name"
