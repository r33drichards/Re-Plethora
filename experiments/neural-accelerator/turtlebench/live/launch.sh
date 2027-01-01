#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
base=deps/bench-live
src=turtlebench/live
observer="$src/bench.jar"
sensor="jars/primary/neural-accelerator.jar"
flags=()
if [[ -n "${TB_MC_ROOT:-}" ]]; then
  base="$TB_MC_ROOT"
  observer="turtlebench/mc_harbor/bench.jar"
  sensor="${TB_MC_SENSOR:-turtlebench/speed/mods/neural.jar}"
  flags=(-Dbench.ledger=true)
  if [[ -n "${TB_MC_TICK_MS:-}" ]]; then
    observer=turtlebench/mc_harbor/bench-fast.jar
    flags+=("-Dbench.tick_ms=$TB_MC_TICK_MS")
  fi
  if [[ -d "$base/world" || -d "$base/ledger" ]]; then
    echo "Use a fresh run directory for Harbor." >&2; exit 1
  fi
fi
mkdir -p "$base"/{mods,classes}
if [[ -e "$base/ready" ]]; then echo "Server already active" >&2; exit 1; fi
if [[ -d server/libraries && ! -d "$base/libraries" ]]; then
  cp -r server/{.fabric,libraries,versions,server.jar} "$base/"
fi
cp deps/launcher.jar "$base/"
cp deps/{cc,api,gametest}.jar "$sensor" "$base/mods/"
cp "$src/startup.lua" "$base/"
export PATH="$PWD/deps/jdk/bin:$PATH"
if [[ -f "$observer" && "${TB_REBUILD:-0}" != 1 ]]; then
  cp "$observer" "$base/mods/"
else
L=deps/gradle-cache/caches
mc=$(find "$L/fabric-loom/minecraftMaven/net/minecraft/minecraft-server" -name '*.jar.backup' | head -1)
cp "$mc" "$base/named.jar"
mc="$base/named.jar"
mappings=$(find "$L/fabric-loom/1.21.1" -name mappings.tiny | head -1)
TR=$(find "$L"/modules-2/files-2.1/{net.fabricmc,org.ow2.asm} -name '*.jar' |paste -sd:)
LIB=$(find "$base"/libraries -name '*.jar' |paste -sd:)
javac -J-XX:TieredStopAtLevel=1 -proc:none -cp "$mc:$LIB" -d "$base/classes" "$src/LiveBench.java"
jar cf "$base/dev.jar" -C "$base/classes" . -C "$src" fabric.mod.json
java -XX:TieredStopAtLevel=1 -cp "$TR" net.fabricmc.tinyremapper.Main "$base/dev.jar" "$base/mods/bench.jar" "$mappings" named intermediary "$mc" --threads=2
fi
if [[ "${TB_BUILD_ONLY:-0}" == 1 ]]; then exit 0; fi
cd "$base"
if [[ -n "${TB_MC_TICK_MS:-}" ]]; then printf '%s\n' "$TB_MC_TICK_MS" > tick_ms; fi
touch throwaway-world
printf 'server-ip=127.0.0.1\nlevel-name=world\nview-distance=3\nsimulation-distance=3\n' >server.properties
exec java -Xmx2G -XX:ActiveProcessorCount=3 -XX:TieredStopAtLevel=1 \
  "${flags[@]}" -Dfabric-api.gametest -Dfabric-api.gametest.report-file=./gametest.xml -jar launcher.jar nogui
