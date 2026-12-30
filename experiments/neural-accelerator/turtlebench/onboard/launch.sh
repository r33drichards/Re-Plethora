#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
base=deps/tb-onboard
src=turtlebench/onboard
if [[ -n "${TB_RUN:-}" ]]; then
  [[ "$TB_RUN" =~ ^[A-Za-z0-9][A-Za-z0-9_-]{0,62}$ ]] || { echo "Invalid run name" >&2; exit 1; }
  base="$base/runs/$TB_RUN"
fi
export TB_BASE="$PWD/$base"
if [[ -e "$base/world" ]]; then
  echo "Choose a fresh TB_RUN name. This runtime already contains a world." >&2
  exit 1
fi
mkdir -p "$base"/{mods,classes}
if [[ -d server/libraries ]]; then cp -r server/{.fabric,libraries,versions,server.jar} "$base/"; fi
cp deps/launcher.jar "$base/"
cp deps/{cc,api,gametest}.jar "$base/mods/"
python3 -B "$src/prepare.py"
export PATH="$PWD/deps/jdk/bin:$PATH"
if [[ -f "$src/evidence/mods/neural.jar" && -f "$src/evidence/mods/trial.jar" && "${TB_REBUILD:-0}" != 1 ]]; then
  cp "$src"/evidence/mods/{neural,trial}.jar "$base/mods/"
  cp "$src/evidence/TreeSensorUpgrade.java" "$base/"
else
L=deps/gradle-cache/caches
mc=$(find "$L/fabric-loom/minecraftMaven/net/minecraft/minecraft-server" -name '*.jar.backup' | head -1)
cp "$mc" "$base/named.jar"
mc="$base/named.jar"
mappings=$(find "$L/fabric-loom/1.21.1" -name mappings.tiny | head -1)
TR=$(find "$L"/modules-2/files-2.1/{net.fabricmc,org.ow2.asm} -name '*.jar' |paste -sd:)
LIB=$(find "$base"/libraries -name '*.jar' |paste -sd:)
API=src/main/java/dev/crabcraft/accelerator
javac -J-XX:TieredStopAtLevel=1 -J-XX:ActiveProcessorCount=2 -proc:none -cp "$mc:$LIB:deps/fast-api.jar:deps/fast-lookup.jar" \
  -d "$base/classes" "$src/Onboard.java" "$base/TreeSensorUpgrade.java" "$API"/{NeuralAccelerator,AcceleratorMod}.java
jar cf "$base/dev.jar" -C "$base/classes" . -C src/main/resources .
java -XX:TieredStopAtLevel=1 -XX:ActiveProcessorCount=2 -cp "$TR" net.fabricmc.tinyremapper.Main "$base/dev.jar" "$base/combined.jar" "$mappings" named intermediary "$mc" deps/fast-api.jar deps/fast-lookup.jar --threads=2
python3 -B - <<'PY'
from zipfile import ZipFile,ZIP_DEFLATED
from pathlib import Path
import os
base=Path(os.environ["TB_BASE"])
with ZipFile(base/"combined.jar") as build, ZipFile(base/"mods/neural.jar","w",ZIP_DEFLATED) as mod, ZipFile(base/"mods/trial.jar","w",ZIP_DEFLATED) as trial:
    for name in build.namelist():
        if name.endswith("/"): continue
        target=trial if name.startswith("dev/crabcraft/onboard/") else mod
        target.writestr(name,build.read(name))
    trial.write("turtlebench/onboard/fabric.mod.json","fabric.mod.json")
PY
fi
cp "$src/startup.lua" "$base/"
cd "$base"
touch throwaway-world
printf 'server-ip=127.0.0.1\nlevel-name=world\nview-distance=3\nsimulation-distance=3\n' >server.properties
java -Xmx2G -XX:ActiveProcessorCount=2 -XX:TieredStopAtLevel=1 \
  -Dfabric-api.gametest -Dfabric-api.gametest.report-file=./gametest.xml \
  -Dtree.mobile=true -Dtree.trace=true -jar launcher.jar nogui 2>&1 | tee server.log
