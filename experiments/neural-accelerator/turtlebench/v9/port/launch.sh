#!/usr/bin/env bash
# Fresh GameTest only. Reuse the audited Java fixture, startup and accelerator verbatim.
set -euo pipefail
cd "$(dirname "$0")/../../.."
if [[ ! ${1:-} =~ ^[A-Za-z0-9][A-Za-z0-9_-]{0,62}$ || $# -gt 2 || ! ${2:-fuel} =~ ^(fuel|pair2|pair3)$ ]]; then
  echo "Usage: bash turtlebench/v9/port/launch.sh NAME [fuel|pair2|pair3]" >&2
  exit 2
fi
base=deps/v9-onboard-$1
test=${2:-fuel}
ref=turtlebench/v8/port
trial="$ref/evidence"
flags=()
if [[ $test == pair* ]]; then
  trial="$ref/paired/${test#pair}"
  flags=(--pair "${test#pair}")
fi
export PATH="$PWD/deps/jdk/bin:$PWD/deps/harbor/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TACT_THREADS=1
mkdir "$base"
mkdir "$base/mods"
cp deps/{api,cc,gametest}.jar turtlebench/speed/mods/neural.jar "$trial/trial.jar" "$base/mods/"
# New world per trial. Share only the read-only vanilla jars.
cp -rs "$PWD"/server/{libraries,versions,server.jar} "$base/"
cp -r server/.fabric "$base/"
cp deps/launcher.jar "$ref/startup.lua" "$base/"
printf '%s\n' "$test" > "$base/case.txt"
python -B - "$base" "$trial/build.json" <<'PY'
from pathlib import Path
from hashlib import sha256
import json, sys
base = Path(sys.argv[1])
pinned = json.loads(Path(sys.argv[2]).read_text())
built = {p.name: sha256(p.read_bytes()).hexdigest() for p in [base/"startup.lua", *(base/"mods").glob("*.jar")]}
if pinned != built:
    raise ValueError("The mods or startup differ from the pinned V8 fixture")
PY
python -B -m turtlebench.v9.port.export --install "$base" "${flags[@]}"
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
echo "GameTest ended. Run python -B -m turtlebench.v9.port.audit --collect FUEL_NAME GOLD2_NAME GOLD3_NAME to archive all three outcomes."
