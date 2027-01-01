#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ -e server/world/level.dat || -e server/world/session.lock ]]; then echo "Use a fresh project directory for this throwaway world." >&2; exit 1; fi
python3 test/world/split.py
mkdir -p server/{mods,world/computercraft/disk/42}
cp build/rig/*.jar deps/{cc,api,gametest}.jar server/mods/
cp deps/launcher.jar server/
cp test/world/startup.lua server/
cp -r floppy/. server/world/computercraft/disk/42/
cd server
echo "server-ip=127.0.0.1" > server.properties
echo "level-name=world" >> server.properties
echo "view-distance=3" >> server.properties
echo "simulation-distance=3" >> server.properties
exec java -Xmx3G -XX:ActiveProcessorCount=4 -Dfabric-api.gametest -Dfabric-api.gametest.report-file=./gametest.xml -Dtree.seed=${TREE_SEED:-42} -jar launcher.jar nogui
