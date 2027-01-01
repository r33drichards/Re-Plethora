#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ $# -ne 2 || ! "$1" =~ ^[a-zA-Z0-9_-]{1,48}$ ]]; then
  echo "Usage: bash turtlebench/mc_harbor/run.sh RUN_ID start|construction|selected|remaining|extra1|extra2|build-v4|general-1|general-2|control-v4|stop|collect" >&2
  exit 2
fi
export TB_MC_ROOT="$PWD/deps/mc-harbor-$1"
export PATH="$PWD/deps/harbor/bin:$PATH"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TACT_THREADS=1 HARBOR_DISABLE_TELEMETRY=1
mkdir -p "$TB_MC_ROOT"
case "$2" in
  start)
    if [[ -e "$TB_MC_ROOT/run.log" ]]; then
      echo "Run exists. Choose a new run ID." >&2
      exit 1
    fi
    exec bash turtlebench/live/launch.sh >"$TB_MC_ROOT/run.log" 2>&1
    ;;
  stop)
    python - <<'PY'
from turtlebench.live import client
from pathlib import Path
import os
client.BASE = Path(os.environ["TB_MC_ROOT"])
if not (client.BASE/"ready").exists():
    raise SystemExit("No running GameTest")
print(client.stop())
PY
    ;;
  construction|selected|remaining|extra1|extra2|build-v4|general-1|general-2|control-v4)
    agent=turtlebench.mc_harbor.agent:MinecraftAgent
    case "$2" in
      build-v4|general-1|general-2|control-v4) agent=turtlebench.mc_harbor.v4_agent:UnifiedAgent ;;
    esac
    python -m turtlebench.mc_harbor.build "$2"
    if [[ -f "$TB_MC_ROOT/tick_ms" ]]; then
      # Overlap Docker startup with the accelerated server's boot. The first
      # client.reset() still waits for GameTest's ready signal under a lock.
      mkdir -p "$TB_MC_ROOT/ledger"
    else
      for i in {1..600}; do
        [[ -f "$TB_MC_ROOT/ready" ]] && break
        sleep 1
      done
      [[ -f "$TB_MC_ROOT/ready" ]] || { echo "GameTest did not start. Inspect $TB_MC_ROOT/run.log" >&2; exit 1; }
    fi
    if [[ -d "$TB_MC_ROOT/jobs/$2" ]]; then echo "Job exists. Use a new run ID." >&2; exit 1; fi
    exec harbor run -p "$TB_MC_ROOT/tasks/$2" -a "$agent" \
      -n 1 -o "$TB_MC_ROOT/jobs" --job-name "$2"
    ;;
  collect)
    python -m turtlebench.mc_harbor.collect
    ;;
  *) echo "Unknown subcommand" >&2; exit 2 ;;
esac
