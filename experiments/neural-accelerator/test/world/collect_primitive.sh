#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/../.."
case ${1-} in
    "") base=raw-run; out=evidence/primitive ;;
    --compact) base=compact-run; out=evidence/compact ;;
    *) echo "Usage: $0 [--compact]" >&2; exit 1 ;;
esac
mkdir -p "$out/audit"
cp "$base"/{primitive-before.csv,primitive-after.csv,primitive-server.tsv,host.csv,test.log,gametest.xml,sensors.jsonl} "$out/"
cp "$base"/world/computercraft/computer/42/{primitive.log,primitive-mount.json} "$out/"
cp "$base"/world/computercraft/disk/42/primitive.lua "$out/"
python3 test/world/raw_view.py "$out" -o "$out"
if [[ -f evidence/primitive/primitive.log && -f evidence/compact/primitive.log ]]; then
    python3 test/world/raw_view.py evidence/primitive evidence/compact -o evidence/comparison
fi
node test/replay-primitive.mjs "$out"
