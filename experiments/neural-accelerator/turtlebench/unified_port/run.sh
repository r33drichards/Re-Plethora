#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
src=turtlebench/unified_port
job=${1:-tb-v4-$(date +%s)}
[[ "$job" =~ ^[A-Za-z0-9_-]+$ && ! -e "$src/results/$job" ]] || { echo "Choose a fresh job ID" >&2; exit 1; }
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" HARBOR_DISABLE_TELEMETRY=1 PYTHONDONTWRITEBYTECODE=1
deps/harbor/bin/harbor run -p "$src/tasks" -a turtlebench.unified_port.agent:OnboardAgent \
  -n 1 -o "$src/results" --job-name "$job"
python3 -B -m turtlebench.unified_port.audit "$job"
