#!/bin/sh
set -eu
cat >/submission.json <<'END'
{"oracle":[["dig","up","dig","stop"],["dig","up","dig","up","dig","stop"],["dig","up","dig","up","dig","up","dig","stop"],["dig","up","dig","stop"],["dig","up","dig","up","dig","stop"],["dig","up","dig","up","dig","up","dig","stop"]]}
END
