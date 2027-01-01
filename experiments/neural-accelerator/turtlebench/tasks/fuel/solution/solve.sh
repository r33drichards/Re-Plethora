#!/bin/sh
set -eu
cat >/submission.json <<'END'
{"oracle":[["refuel","stop"],["stop"],["refuel","stop"],["stop"],["refuel","stop"],["stop"]]}
END
