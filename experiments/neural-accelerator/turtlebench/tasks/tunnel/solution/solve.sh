#!/bin/sh
set -eu
cat >/submission.json <<'END'
{"oracle":[["dig","forward","dig","forward","stop"],["dig","forward","dig","forward","dig","forward","stop"],["dig","forward","dig","forward","dig","forward","dig","forward","stop"],["dig","forward","dig","forward","stop"],["dig","forward","dig","forward","dig","forward","stop"],["dig","forward","dig","forward","dig","forward","dig","forward","stop"]]}
END
