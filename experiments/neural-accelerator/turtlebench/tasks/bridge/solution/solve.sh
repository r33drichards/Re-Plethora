#!/bin/sh
set -eu
cat >/submission.json <<'END'
{"oracle":[["placeDown","forward","placeDown","stop"],["placeDown","forward","placeDown","forward","placeDown","stop"],["placeDown","forward","placeDown","forward","placeDown","forward","placeDown","stop"],["placeDown","forward","placeDown","stop"],["placeDown","forward","placeDown","forward","placeDown","stop"],["placeDown","forward","placeDown","forward","placeDown","forward","placeDown","stop"]]}
END
