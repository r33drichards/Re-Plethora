#!/bin/sh
set -eu
cat >/submission.json <<'END'
{"oracle":[["place","up","place","stop"],["place","up","place","up","place","stop"],["place","up","place","up","place","up","place","stop"],["place","up","place","stop"],["place","up","place","up","place","stop"],["place","up","place","up","place","up","place","stop"]]}
END
