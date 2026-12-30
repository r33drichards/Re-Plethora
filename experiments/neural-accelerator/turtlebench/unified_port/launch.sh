#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
src=turtlebench/unified_port
[[ "$1" =~ ^[A-Za-z0-9_-]+$ ]] || exit 1
base="$src/.runtime/$1"
mkdir -p "$src/.runtime"
mkdir "$base" "$base/mods"
for cached in server/{.fabric,libraries,versions,server.jar}; do
  if [[ -e "$cached" ]]; then cp -r "$cached" "$base/"; fi
done
cp deps/launcher.jar "$base/"
cp deps/{cc,api,gametest}.jar turtlebench/speed/mods/neural.jar \
  turtlebench/onboard/evidence/mods/trial.jar "$base/mods/"
python3 -B "$src/prepare.py" "$base"
export PATH="$PWD/deps/jdk/bin:$PATH"
cd "$base"
touch throwaway-world
printf 'server-ip=127.0.0.1\nlevel-name=world\nlevel-seed=20260101\nview-distance=3\nsimulation-distance=3\n' >server.properties
exec java -Xmx2G -XX:ActiveProcessorCount=2 -XX:TieredStopAtLevel=1 \
  -Dfabric-api.gametest -Dfabric-api.gametest.report-file=./gametest.xml \
  -Dtree.mobile=true -Dtree.trace=true -jar launcher.jar nogui
