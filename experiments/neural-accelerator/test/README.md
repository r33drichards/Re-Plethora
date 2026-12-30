# TACT reference checks

Use an isolated checkout for a fresh run. The scripts regenerate the floppy and write logs under `test/results/`. The original prototype archive was unavailable. The seven-tool schema and 12 prompts in `reference.mjs` are new. The model, tokenizer, schema formatter and JavaScript engine are pinned to the TACT revision in `run.sh`.

## Reproduce

1. Provide JDK 21 through `JAVA_HOME` or `deps/jdk`, Node 22 or later, npm, Git, curl, Python 3.10+ and NumPy.
2. From the project root, run `bash test/run.sh`. For only the prepared floppy, use `bash test/run.sh --prepare-only`. The script checks pinned Git revisions and the CC jar, packs the model, runs JavaScript, compiles the WAT fixture with WABT, then runs each standalone test in a separate Java process.
3. In the test world, run `/disk/bench.lua` while the accelerator and disk drive are next to the computer. Save `bench.log`, `bench.csv` and `projection.csv` from its local filesystem. The benchmark never executes generated calls.
4. Run `python3 test/verify.py PATH_TO_SAVED_GAME_FILES`. The verifier checks the logged parity flags, token counts, generated text, reference call arguments and sample counts. It prints JSON summaries. With no argument, it checks `test/results/cobalt/`.

## What the results mean

- `results/inputs.txt` records SHA-256 values, raw byte counts and safetensors offsets. `prepare.py` uses NumPy int32 matrix multiplication to calculate the independent reference. Each kernel invocation compares all 2,048 output bytes, including the warm-ups.
- `results/upstream.json` stores the original JavaScript engine's schema and prompt IDs, generated IDs, decoded text, expected calls and timings. Prompt and schema limits match the upstream web worker. Output lengths count generated tokens excluding EOS. Encoding includes tokenization, generation includes the EOS prediction. Times exclude final detokenization and logs.
- `results/cobalt/` is a standalone Java 21 run. The Cobalt 0.7.3 VM comes from the pinned wasmcraft repository. `CobaltBench.java` exposes the methods annotated with CC's actual LuaFunction annotation using a reflection adapter. Only the in-world run measures Minecraft and CC peripheral registration and scheduling.
- `projection.csv` has 20 warm-up calls, 80 single timed calls and ten batches of 20 calls. The in-world timer is millisecond UTC, so the per-batch means are useful for very short calls. `bench.csv` reports the first request after binding and all subsequent requests in order.
- `baselines.csv` uses a separate VM and interleaves native Java, direct Lua, Lua with a 256-entry lookup table and Wasm under identical trial counts. Each gets three warm-ups and seven measured calls. Memory is preloaded. Each call includes obtaining the output string. `kernel.wat` exposes a local projection on the warm reactor instance. The benchmark uses Crabcraft's production reactor loader, precompiles through wasmcraft's source transpiler, asserts two compiled functions, checks actual mode and rejects interpreter fallbacks after every invocation. It exercises neither a cluster nor a remote call.
- To repeat those four kernels in CC, run `bash test/wasm.sh --floppy` before copying the disk. This stages the two unmodified third-party runtimes and test files. Run `/disk/test/baselines.lua` separately at the dock. The default prepared floppy omits these optional files.
- The cloud machine had substantial CPU contention during host checks. Use recorded distributions, and keep different VM runs separate. The single projection does not measure full inference or turtle movement.
