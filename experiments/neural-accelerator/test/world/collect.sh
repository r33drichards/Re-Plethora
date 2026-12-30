#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/../.."
case "${1-}" in
    with-drop|traced) ;;
    *) echo "Usage: $0 with-drop|traced" >&2; exit 1 ;;
esac
base=$1
out=evidence/$base
mkdir -p "$out/audit"
cp "$base"/{harvest-before.csv,harvest-after.csv,harvest-server.tsv,host.csv,test.log,gametest.xml} "$out/"
cp "$base"/world/computercraft/computer/42/{harvest.log,harvest-mount.json} "$out/"
cp "$base"/world/computercraft/disk/42/harvest.lua "$out/"
if [[ $base == traced ]]; then
    cp "$base"/{sensors.jsonl,world/computercraft/computer/42/commands.jsonl} "$out/"
fi
python3 test/audit.py "$out"
python3 test/world/telemetry.py "$out"
python3 test/world/performance.py "$out" > "$out/audit/performance.json"
python3 test/world/saved_chest.py "$base/world" "$out/harvest.log" > "$out/audit/saved-chest.json"
node test/replay.mjs "$out"
