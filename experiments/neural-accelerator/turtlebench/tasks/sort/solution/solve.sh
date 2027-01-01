#!/bin/sh
set -eu
cat >/submission.json <<'END'
{"oracle":[["dropDown","stop"],["select2","dropDown","stop"],["select2","dropDown","stop"],["dropDown","stop"],["dropDown","stop"],["select2","dropDown","stop"]]}
END
