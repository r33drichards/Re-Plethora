#!/bin/sh
set -eu
cat >/submission.json <<'END'
{"oracle":[["forward","stop"],["turnRight","forward","forward","stop"],["turnLeft","forward","forward","forward","stop"],["turnRight","forward","stop"],["turnLeft","forward","forward","stop"],["forward","forward","forward","stop"]]}
END
