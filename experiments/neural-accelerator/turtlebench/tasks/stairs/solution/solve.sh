#!/bin/sh
set -eu
cat >/submission.json <<'END'
{"oracle":[["placeDown","up","forward","placeDown","stop"],["placeDown","up","forward","placeDown","up","forward","placeDown","stop"],["placeDown","up","forward","placeDown","up","forward","placeDown","up","forward","placeDown","stop"],["placeDown","up","forward","placeDown","stop"],["placeDown","up","forward","placeDown","up","forward","placeDown","stop"],["placeDown","up","forward","placeDown","up","forward","placeDown","up","forward","placeDown","stop"]]}
END
