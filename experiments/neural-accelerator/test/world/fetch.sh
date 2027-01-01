#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p deps
fetch_jar() {
    local dest=deps/$1.jar
    if [[ ! -f "$dest" ]]; then curl -fLsS --retry 3 "$2" -o "$dest"; fi
    echo "$3  $dest" | sha256sum --check -
}
fetch_jar cc 'https://cdn.modrinth.com/data/gu7yAYhd/versions/zHGrlWIc/cc-tweaked-1.21.1-fabric-1.123.0.jar' 2a8e789b9ea6950d51bbeba88553ddf2de47f9e7c1a783b8d489334975f490f3
fetch_jar api 'https://cdn.modrinth.com/data/P7dR8mSH/versions/5SwzqWUu/fabric-api-0.116.18%2B1.21.1.jar' 1cb46442dda6d3be9979a2619610eb1c1f6641cd7ed7cb3eec058589ce9eed46
fetch_jar gametest 'https://maven.fabricmc.net/net/fabricmc/fabric-api/fabric-gametest-api-v1/2.0.5+6fc22b9919/fabric-gametest-api-v1-2.0.5+6fc22b9919.jar' 8d7efad10a5ed4c5eec43f134f9e441f0d09ca6c442ee67f16ee18b054a5f6b4
fetch_jar launcher 'https://meta.fabricmc.net/v2/versions/loader/1.21.1/0.18.0/1.1.0/server/jar' f87ffd78235c6443803b52a8c87e83fb4e7130fdab2455322b85aedfae671a9e
python3 test/world/compile-api.py
