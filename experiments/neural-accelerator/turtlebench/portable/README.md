# Run the sensor policy on a CC turtle

The policy recommends **one command per observation**. The frozen TACT encoder reads the instruction once. A trained three-layer network combines that vector with 146 sensor features. The command and its softmax probability are returned to your Lua controller. Nothing in this package executes commands.

## Versions

Use **V3** with the reserve comparison for the recorded final experiment. In the source directory, `adapter.f32` is V1, `robust.f32` is V2 and `calibrated.f32` is V3. Deploy one file under the name `adapter.f32`. The standalone deployment ZIP already uses V3. Its exact instruction and weights match the final onboard trial.

## Files and quick check

Place `adapter.lua`, `adapter.f32`, `recommend.lua` and `fuel-return.json` beside the original `floppy/tact.lua` and `floppy/model/` on the floppy. The trained sidecar weights are 387,224 bytes, little-endian float32. The original safetensors stay unchanged.

With the disk mounted at `/disk` and a `neural_accelerator` peripheral attached, run

```text
/disk/recommend.lua /disk/fuel-return.json --reserve
```

This reads a stored training observation just after the first forward move. Its expected command is `back`. Use `--reserve` for V2 or V3. Omitting it reproduces V1’s original fuel feature.

## Integrating with a controller

```lua
local A = dofile("/disk/adapter.lua")
local accelerator = assert(peripheral.find("neural_accelerator"))
local policy = A.load("/disk", accelerator, true)
policy:bind(goal)
local action, probability = policy:predict(observation)
```

Bind while docked, keep the policy in memory and call `predict` again with each fresh observation. Bind a new instruction while the accelerator is available. A moving turtle can lose its docked drive and fixed accelerator. Rebinding uses the accelerator, while a bound policy needs only the loaded Lua tables.

The 20 output names match `turtlebench.world.ACTIONS`. The training interface uses `select1` for `turtle.select(1)`, `select2` for `turtle.select(2)`, and `refuel` for `turtle.refuel(1)`. `stop` ends the episode. Check bounds, block protection and command validity before any actuation. Softmax scores alone do not establish safety.

## Observation format

Supply the same fields as `World.observe()`. See [fuel-return.json](fuel-return.json) for a full example.

- `pos` is [x, y, z] relative to the starting pose. Y increases upward. `facing` is south (+Z), west (−X), north (−Z) or east (+X).
- `fuel` is a numeric movement budget. `slot` is one-based. `items` holds [slot, item ID, count] rows. `previous` is the previous command or `start`.
- `blocks` holds [dx, dy, dz, block ID] rows. `floor` is the block immediately below, including `air`. Include crop age such as `wheat[age=7]`. Both bare IDs and IDs beginning with `minecraft:` work.
- `entities` contains loose item rows [dx, dy, dz, item ID, count]. `fuel_chest` is an optional [dx, dy, dz] offset to the known fuel supply. Omit it when absent. All offsets use world axes relative to the current turtle.
- The test scanner omits some terrain and block properties. The host experiment supplemented readings with pose, terrain and crop state from its GameTest observer. A real controller must provide equivalent observations. The adapter itself does not track pose or find a supply chest.

The optional third argument in `A.load("/disk", accelerator, true)` selects the reserve variant. It uses the same weights and changes two inputs only. For an identified fuel chest it compares fuel with the cells before the first bedrock block along the forward ray out to 24 blocks. Without visible bedrock that count is zero. The default comparison uses a fixed 40 units. The reserve variant requires bedrock rows in the observation.

## Reproduce the port check

Use the project root and its local Python environment. With the pinned TACT and wasmcraft sources in `upstream/`, run

```sh
export TACT_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
deps/harbor/bin/python -m turtlebench.portable.export
deps/harbor/bin/python -m turtlebench.portable.cache_goals
deps/harbor/bin/python -m turtlebench.portable.check
```

The calibration script in the main guide exports V3. The middle command is optional when `verification-goals.npz` is present. These vectors are used only by the verification script. `check.py` runs the Lua sidecar on standalone Cobalt and compares it to the Python policy on the same recorded inputs. The scope is numerical portability using cached instruction vectors. This does not measure task accuracy or test the complete Lua policy in Minecraft.
