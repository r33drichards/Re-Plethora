#!/bin/sh
set -eu
cat >/submission.json <<'END'
{"oracle":[["dig","up","dig","down","dropDown","stop"],["dig","up","dig","up","dig","down","down","dropDown","stop"],["dig","up","dig","up","dig","up","dig","down","down","down","dropDown","stop"],["dig","up","dig","down","dropDown","stop"],["dig","up","dig","up","dig","down","down","dropDown","stop"],["dig","up","dig","up","dig","up","dig","down","down","down","dropDown","stop"]]}
END
