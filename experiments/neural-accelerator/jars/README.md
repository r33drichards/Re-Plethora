# Remapped builds

* `neural-accelerator.jar` contains the block, sensor and optional mobile accelerator. Tested server-side with Minecraft Java 1.21.1, Java 21, Fabric Loader 0.18.0, Fabric API 0.116.18+1.21.1 and CC:Tweaked 1.123.0.
* `mangrove-test.jar` contains the disposable GameTest observer only.
* `loom-combined.jar` is the original Gradle output used as input to `test/world/split.py`. Use the separated jars to run the fixture. Do not load multiple copies of the same mod.
* Subdirectories retain the specific archives used for each trial. Primary used a direct Tiny Remapper build. The later trials used Loom. ZIP timestamps can change file hashes for identical class contents. `positive/` is the separate dedicated-server control. See `SHA256SUMS` for all archives.

No Minecraft, Fabric or CC distribution is included.
