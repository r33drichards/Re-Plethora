#!/bin/sh
set -eu
cat >/submission.json <<'END'
{"oracle":[["dig","place","stop"],["dig","place","stop"],["dig","place","stop"],["dig","place","stop"],["dig","place","stop"],["dig","place","stop"]]}
END
