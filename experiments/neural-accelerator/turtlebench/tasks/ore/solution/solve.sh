#!/bin/sh
set -eu
cat >/submission.json <<'END'
{"oracle":[["dig","stop"],["stop"],["stop"],["dig","stop"],["dig","stop"],["stop"]]}
END
