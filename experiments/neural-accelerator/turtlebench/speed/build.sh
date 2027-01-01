#!/usr/bin/env bash
# Compile the same Y>=66 bedrock variant prepared by onboard/prepare.py.
set -euo pipefail
cd "$(dirname "$0")/../.."
base=${TB_BASE:?Invoke through run.sh}
src=turtlebench/speed
API=src/main/java/dev/crabcraft/accelerator
cp "$src/startup.lua" "$base/"
if [[ "${TB_REBUILD:-0}" != 1 && -f "$src/mods/neural.jar" && -f "$src/mods/TreeSensorUpgrade.java" ]] && cmp -s "$src/mods/TreeSensorUpgrade.java" "$base/TreeSensorUpgrade.java"; then
  cp "$src/mods/neural.jar" "$base/mods/"
  exit 0
fi
L=deps/gradle-cache/caches
mc=deps/fast-mc.jar
mappings=deps/fast.tiny
TR=$(find "$L"/modules-2/files-2.1/{net.fabricmc,org.ow2.asm} -name '*.jar' |paste -sd:)
LIB=$(find "$base"/libraries -name '*.jar' |paste -sd:)
javac -J-XX:TieredStopAtLevel=1 -J-XX:ActiveProcessorCount=2 -proc:none -cp "$mc:$LIB:deps/fast-api.jar:deps/fast-lookup.jar" \
  -d "$base/classes" "$base/TreeSensorUpgrade.java" "$API"/{NeuralAccelerator,AcceleratorMod}.java
jar cf "$base/dev.jar" -C "$base/classes" . -C src/main/resources .
java -XX:TieredStopAtLevel=1 -XX:ActiveProcessorCount=2 -cp "$TR" net.fabricmc.tinyremapper.Main "$base/dev.jar" "$base/mods/neural.jar" "$mappings" named intermediary "$mc" deps/fast-api.jar deps/fast-lookup.jar --threads=2
