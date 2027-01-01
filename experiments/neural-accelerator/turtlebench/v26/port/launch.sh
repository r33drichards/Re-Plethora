#!/usr/bin/env bash
# Fresh GameTest only. Reuse the audited V8 startup, mods and accelerator with a new grader.
set -euo pipefail
cd "$(dirname "$0")/../../.."
profile=()
if [[ ${1:-} == --challenger ]]; then profile=(--challenger); shift; fi
if [[ ! ${1:-} =~ ^[A-Za-z0-9][A-Za-z0-9_-]{0,62}$ || $# -gt 2 || ! ${2:-product2} =~ ^(product2|product3|missing2|missing3)$ ]]; then
  echo "Usage: bash turtlebench/v26/port/launch.sh [--challenger] NAME [product2|product3|missing2|missing3]" >&2
  exit 2
fi
base=deps/v26-onboard-$1
test=${2:-product2}
ref=turtlebench/v8/port
trial=turtlebench/v26/port
export PATH="$PWD/deps/jdk/bin:$PWD/deps/harbor/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TACT_THREADS=1
mkdir "$base"
mkdir "$base/mods"
cp -al deps/{api,cc,gametest}.jar turtlebench/speed/mods/neural.jar "$trial/trial.jar" "$base/mods/"
# These cached entries are immutable JARs. Game files and worlds remain private.
cp -al server/{libraries,versions,server.jar,.fabric} "$base/"
cp -al deps/launcher.jar "$base/"
cp "$ref/startup.lua" "$base/"
printf '%s\n' "$test" > "$base/case.txt"
python -B - "$base" "$ref/paired/2/build.json" <<'PY'
from pathlib import Path
from hashlib import sha256
import json, sys
base = Path(sys.argv[1])
pinned = json.loads(Path(sys.argv[2]).read_text())
built = {p.name: sha256(p.read_bytes()).hexdigest() for p in [base/"startup.lua", *(base/"mods").glob("*.jar")]}
if set(pinned)!=set(built) or any(pinned[k]!=built[k] for k in pinned if k!="trial.jar"):
    raise ValueError("The mods or startup differ from the pinned V8 fixture")
PY
python -B -m turtlebench.v26.port.export "${profile[@]}" --install "$base" --case "$test"
(
  cd "$base"
  touch throwaway-world
  printf 'eula=true\n' > eula.txt
  printf 'server-ip=127.0.0.1\nlevel-name=world\nlevel-seed=20260101\nview-distance=3\nsimulation-distance=3\n' > server.properties
  status=0
  java -Xmx2G -XX:ActiveProcessorCount=2 -XX:TieredStopAtLevel=1 \
    -Dfabric-api.gametest -Dfabric-api.gametest.report-file=./gametest.xml \
    -Dtree.mobile=true -Dtree.trace=true -jar launcher.jar nogui >server.log 2>&1 || status=$?
  printf '%d\n' "$status" > exit.txt
  # A valid, failed trial has receipts. Missing evidence is an infrastructure error.
  test -s gametest.xml && test -s after.json && test -s world/computercraft/computer/42/onboard.jsonl
)
echo "GameTest ended. Use turtlebench.v26.port.audit to archive outcomes for this profile."
