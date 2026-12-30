#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
run=${1:?Specify run ID}
mode=${2:-fast}
[[ "$run" =~ ^[A-Za-z0-9][A-Za-z0-9_-]{0,62}$ ]] || { echo "Invalid run name" >&2; exit 1; }
[[ "$mode" == "stock" || "$mode" == "fast" ]] || exit 1
base=deps/tb-speed/$run
src=turtlebench/onboard
speed=turtlebench/speed
export TB_BASE="$PWD/$base" TB_HEAD=turtlebench/portable/calibrated.f32 TB_GOAL_FILE="$src/terse-goal.txt"
if [[ -e "$base" || -e "$speed/results/$run" ]]; then
  echo "Run ID already used. Choose a fresh ID." >&2
  exit 1
fi
stock=${TB_STOCK:-baseline}
if [[ "$mode" == fast ]]; then
  if ! [[ "$stock" =~ ^[A-Za-z0-9][A-Za-z0-9_-]{0,62}$ ]] ||
      [[ ! -f "$speed/results/$stock/mode" || "$(cat "$speed/results/$stock/mode")" != stock ]]; then
    echo "Expected a completed stock run in TB_STOCK." >&2
    exit 1
  fi
fi
for dep in deps/{cc,api,gametest,launcher}.jar; do
  if [[ ! -s "$dep" ]]; then
    bash test/world/fetch.sh
    break
  fi
done
mkdir -p deps/tb-speed
mkdir "$base"
mkdir -p "$base"/{mods,classes}
# These caches are optional. Fabric downloads missing dependencies on first use.
for cache in server/{.fabric,libraries,versions,server.jar}; do
  if [[ -e "$cache" ]]; then cp -r "$cache" "$base/"; fi
done
cp deps/launcher.jar "$base/"
cp deps/{cc,api,gametest}.jar "$base/mods/"
python3 -B "$src/prepare.py"
export PATH="$PWD/deps/jdk/bin:$PATH"
cp "$src/evidence/mods/trial.jar" "$base/mods/"
if [[ "$mode" == stock ]]; then
  cp "$src/evidence/mods/neural.jar" "$base/mods/"
  cp "$src/evidence/TreeSensorUpgrade.java" "$base/"
  cp "$src/startup.lua" "$base/"
else
  if [[ "$stock" != baseline ]]; then printf '%s\n' "$stock" >"$base/stock-id"; fi
  bash "$speed/build.sh"
fi
printf '%s\n' "$mode" >"$base/mode"
(
cd "$base"
touch throwaway-world
printf 'server-ip=127.0.0.1\nlevel-name=world\nlevel-seed=20260101\nview-distance=3\nsimulation-distance=3\n' >server.properties
java -Xmx2G -XX:ActiveProcessorCount=2 -XX:TieredStopAtLevel=1 \
  -Dfabric-api.gametest -Dfabric-api.gametest.report-file=./gametest.xml \
  -Dtree.mobile=true -Dtree.trace=true -jar launcher.jar nogui 2>&1 | tee server.log
)
python3 -B "$speed/audit.py" "$run" --collect
