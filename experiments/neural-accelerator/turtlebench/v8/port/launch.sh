#!/usr/bin/env bash
# Build only the GameTest fixture. The existing accelerator and CC mods stay pinned.
set -euo pipefail
cd "$(dirname "$0")/../../.."
if [[ ! ${1:-} =~ ^[A-Za-z0-9][A-Za-z0-9_-]{0,62}$ || $# -gt 2 || ! ${2:---build-only} =~ ^(--build-only|pair2|pair3)$ ]]; then
  echo "Usage: bash turtlebench/v8/port/launch.sh NAME [--build-only|pair2|pair3]" >&2
  exit 2
fi
src=turtlebench/v8/port
base=deps/v8-onboard-$1
export PATH="$PWD/deps/jdk/bin:$PWD/deps/harbor/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TACT_THREADS=1
mkdir "$base"
mkdir "$base"/{mods,classes}
cp deps/{api,cc,gametest}.jar turtlebench/speed/mods/neural.jar "$base/mods/"
if [[ ${2:-} == pair* ]]; then
  python -B -m turtlebench.v8.port.pair "$base" "${2#pair}"
else
  sed 's/storage_capacity\\":8388608L/storage_capacity\\":7000000L/' turtlebench/onboard/Onboard.java > "$base/Onboard.java"
fi
grep -q '7000000L' "$base/Onboard.java"
cache=deps/gradle-cache/caches
mc=$(find "$cache/fabric-loom/minecraftMaven/net/minecraft/minecraft-server" -name '*.jar.backup' -print -quit)
mapping=$(find "$cache/fabric-loom/1.21.1" -name mappings.tiny -print -quit)
remapper=$(find "$cache"/modules-2/files-2.1/{net.fabricmc,org.ow2.asm} -name '*.jar' | paste -sd:)
libraries=$(find server/libraries -name '*.jar' | paste -sd:)
cp "$mc" "$base/named.jar"
javac -J-XX:TieredStopAtLevel=1 -J-XX:ActiveProcessorCount=2 -proc:none \
  -cp "$base/named.jar:$libraries" -d "$base/classes" "$base/Onboard.java"
jar cf "$base/dev.jar" -C "$base/classes" .
java -XX:TieredStopAtLevel=1 -XX:ActiveProcessorCount=2 -cp "$remapper" net.fabricmc.tinyremapper.Main \
  "$base/dev.jar" "$base/remapped.jar" "$mapping" named intermediary "$base/named.jar" --threads=2
python -B - "$base" <<'PY'
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
base = Path(sys.argv[1])
name = "dev/crabcraft/onboard/Onboard.class"
with ZipFile(base/"remapped.jar") as src, ZipFile(base/"mods/trial.jar", "x") as jar:
    jar.writestr(ZipInfo(name), src.read(name), compress_type=ZIP_DEFLATED)
    jar.writestr(ZipInfo("fabric.mod.json"), Path("turtlebench/onboard/fabric.mod.json").read_bytes(),
                 compress_type=ZIP_DEFLATED)
PY
if [[ ${2:-} == --build-only ]]; then exit 0; fi
cp -r server/{.fabric,libraries,versions,server.jar} "$base/"
cp deps/launcher.jar "$src/startup.lua" "$base/"
if [[ ${2:-} != pair* ]]; then python -B -m turtlebench.v8.port.export --install "$base"; fi
(
  cd "$base"
  touch throwaway-world
  printf 'eula=true\n' > eula.txt
  printf 'server-ip=127.0.0.1\nlevel-name=world\nlevel-seed=20260101\nview-distance=3\nsimulation-distance=3\n' > server.properties
  java -Xmx2G -XX:ActiveProcessorCount=2 -XX:TieredStopAtLevel=1 \
    -Dfabric-api.gametest -Dfabric-api.gametest.report-file=./gametest.xml \
    -Dtree.mobile=true -Dtree.trace=true -jar launcher.jar nogui 2>&1 | tee server.log
)
if [[ ${2:-} != pair* ]]; then python -B -m turtlebench.v8.port.audit --collect "$1"; fi
