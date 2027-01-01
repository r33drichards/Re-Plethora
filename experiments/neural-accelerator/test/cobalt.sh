#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
jdk=${JAVA_HOME:-deps/jdk}
cp=deps/cc.jar:upstream/wasmcraft/vendor/Cobalt-0.7.3.jar
mkdir -p deps/test-classes test/results/cobalt
"$jdk/bin/javac" -cp "$cp" -d deps/test-classes test/CobaltBench.java src/main/java/dev/crabcraft/accelerator/NeuralAccelerator.java
exec "$jdk/bin/java" -Xmx1G -cp "$cp:deps/test-classes" CobaltBench "${1:-bench}"
