#!/usr/bin/env bash
# Build only the GameTest fixture. The existing accelerator and CC mods stay pinned.
set -euo pipefail
cd "$(dirname "$0")/../../.."
export PATH="$PWD/deps/jdk/bin:$PWD/deps/harbor/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
base=$(mktemp -d "$PWD/deps/v26-game.XXXXXX")
mkdir "$base"/{classes,mods}
cp turtlebench/v26/port/Onboard.java "$base/"
cache=deps/gradle-cache/caches
mc=$(find "$cache/fabric-loom/minecraftMaven/net/minecraft/minecraft-server" -name '*.jar.backup' -print -quit)
mapping=$(find "$cache/fabric-loom/1.21.1" -name mappings.tiny -print -quit)
remapper=$(find "$cache"/modules-2/files-2.1/{net.fabricmc,org.ow2.asm} -name '*.jar' | paste -sd:)
libraries=$(find server/libraries -name '*.jar' | paste -sd:)
ln "$mc" "$base/named.jar"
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
if [[ ${1:-} == --check ]]; then
  cmp "$base/mods/trial.jar" turtlebench/v26/port/trial.jar
else
  test ! -e turtlebench/v26/port/trial.jar
  cp "$base/mods/trial.jar" turtlebench/v26/port/trial.jar
fi
