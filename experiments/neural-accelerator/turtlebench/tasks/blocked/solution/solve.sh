#!/bin/sh
set -eu
cat >/submission.json <<'END'
{"oracle":[["forward","stop"],["stop"],["stop"],["forward","stop"],["stop"],["stop"]]}
END
