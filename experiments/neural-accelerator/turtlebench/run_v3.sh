#!/usr/bin/env bash
# Historical V3 comparison. Every policy sees real CC:Tweaked observations.
set -euo pipefail
cd "$(dirname "$0")/.."
name=${1:-live-$(date +%s)}
if [[ $# -gt 1 || ! "$name" =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]{0,38}$ ]]; then
  echo "Usage: bash turtlebench/run_v3.sh [new-run-id]" >&2
  exit 2
fi
job="tb-onboard-$name"
results=turtlebench/mc_harbor/results
for path in "deps/harbor-jobs/$job" "$results/$name-coverage" \
            "$results/$name"{,-1,-2} "deps/mc-harbor-$name"{,-1,-2}; do
  if [[ -e "$path" ]]; then
    echo "Existing run at $path. Choose a new run ID." >&2
    exit 1
  fi
done
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH"
python -c 'import harbor, torch, sentencepiece, safetensors'
docker compose version
# Avoid sharing the timed server's CPU with the bulk coverage tests.
bash turtlebench/harbor_onboard/run.sh "$job"
bash turtlebench/mc_harbor/full.sh "$name"
python -B -m turtlebench.mc_harbor.coverage --base "$name" --extra1 "$name-1" --extra2 "$name-2" \
  --onboard "deps/harbor-jobs/$job" --out "$results/$name-coverage"
