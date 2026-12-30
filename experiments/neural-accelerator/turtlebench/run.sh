#!/usr/bin/env bash
# Default evaluation. Every policy sees real CC:Tweaked observations.
set -euo pipefail
cd "$(dirname "$0")/.."
name=${1:-live-$(date +%s)}
if [[ $# -gt 1 || ! "$name" =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]{0,38}$ ]]; then
  echo "Usage: bash turtlebench/run.sh [new-run-id]" >&2
  exit 2
fi
job="tb-onboard-$name"
json="json-$name"
sft="sft-$name"
results=turtlebench/mc_harbor/results
for path in "turtlebench/unified_port/results/$job" \
            "$results/$name"{,-1,-2} "deps/mc-harbor-$name"{,-1,-2} \
            "turtlebench/json_harbor/results/$json"{,-1,-2} "deps/mc-harbor-$json"{,-1,-2} \
            "turtlebench/sft_harbor/results/$sft"{,-1,-2} "deps/mc-harbor-$sft"{,-1,-2}; do
  if [[ -e "$path" ]]; then
    echo "Existing run at $path. Choose a new run ID." >&2
    exit 1
  fi
done
export TACT_THREADS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 HARBOR_DISABLE_TELEMETRY=1
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH"
python -c 'import harbor, torch, sentencepiece, safetensors'
docker compose version
# Each job uses the same V4 checkpoint. The Lua export is verified before launch.
python -B - <<'VERIFY'
from hashlib import sha256
from pathlib import Path
import json
base = Path("turtlebench")
port = base / "unified_port"
info = json.loads((port / "adapter.json").read_text())
for path, key in [(base / "models/unified.npz", "source_sha256"), (port / "adapter.f32", "sha256")]:
    if sha256(path.read_bytes()).hexdigest() != info[key]:
        raise SystemExit("Checkpoint changed. Run python -m turtlebench.unified_port.export first.")
model = base / "models/json_sft.json"
tuned = json.loads(model.read_text())
for filename in ("unified.npz", "json_sft.npz"):
    if sha256((model.parent/filename).read_bytes()).hexdigest() != tuned["sha256"][filename]:
        raise SystemExit("Run python -m turtlebench.json_sft for this V4 checkpoint first.")
VERIFY
python -B -m unittest turtlebench.test_primitive
bash turtlebench/unified_port/run.sh "$job"
bash turtlebench/mc_harbor/unified.sh "$name"
bash turtlebench/json_harbor/run.sh "$json"
bash turtlebench/sft_harbor/run.sh "$sft"
python -B -m turtlebench.compare --decision "$name" --json "$json" --sft "$sft"
python -B turtlebench/unified_review/build.py --decision "$name" --json "$json" --sft "$sft" \
    --out "turtlebench/json_harbor/results/$json/review.html"
