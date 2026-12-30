# Scanner snapshots in Minecraft 1.21.1

A scanner exposes `observe([radius])`. A single server-thread callback collects the current block and optional entity results. The data is fresh each time. Existing `scan()` still includes air and loads chunks, and `sense()` still returns its usual list of entity metadata.

```lua
local scanner = assert(peripheral.find("plethora:scanner"))
local frame = scanner.observe(4)
print(frame.radius, frame.below, #frame.blocks)
if frame.entities then
  for _, entity in ipairs(frame.entities) do
    print(entity.name, entity.x, entity.y, entity.z)
  end
end
```

* `blocks` contains the normal scan rows in relative X, Y, Z order, omitting air and unloaded chunks. An absent position can be air or unknown. Use `scan()` if the distinction matters.
* `below` is the block identifier directly under the scanner when the origin chunk is loaded. Use it to avoid a second call for a floor check.
* With a sensor in the same module container or on the other side of a turtle, `entities` contains the ordinary `sense()` rows within the requested radius. Without one this field is absent. A scanner plus a pickaxe therefore gives a turtle only block data. A scanner plus a sensor occupies both sides.
* Radius is an integer from 1 through the scanner range, capped by the sensor range when present. Omitting it uses the common maximum. The result includes the effective radius.
* The method charges the normal bulk costs and configured base prices of the participating reads. An administrator may set an additional price for `plethora:scanner:observe`. The method checks the available modules again after an energy wait.

## Run the block traversal GameTest

From the repository root with JDK 21 available, run the standalone test project in a disposable directory.

```sh
bash gradlew -p tests/scanner runGametest
```

The project compiles the production ScannerVolume source directly. The test checks dense and loaded-only rows against vanilla world reads, including coordinates on both sides of zero, section and chunk boundaries, the world height limits, a block change between scans and an unloaded location. The XML report goes to `tests/scanner/build/scanner-world/gametest.xml`. This test isolates the traversal from the mod's optional integrations.

## Check the peripheral in a modded world

On a spare turtle with a scanner and a sensor, run the following Lua with an item on the ground nearby. Keep the turtle still while checking the result.

```lua
local scanner = assert(peripheral.find("plethora:scanner"))
assert(not pcall(scanner.observe, 0))
assert(not pcall(scanner.observe, 1000000))
local frame = scanner.observe(4)
assert(frame.radius == 4 and type(frame.entities) == "table")
assert(#frame.entities > 0, "Place an item near the turtle")
local found, block = turtle.inspectDown()
assert(not found or frame.below == block.name)
for _, b in ipairs(frame.blocks) do
  assert(b.name ~= "minecraft:air" and math.max(math.abs(b.x), math.abs(b.y), math.abs(b.z)) <= 4)
end
```

Replace the sensor with a pickaxe and check `assert(scanner.observe(4).entities == nil)`. Reinstall the sensor and check that entities return. This also checks that a previous snapshot cannot keep granting sensor access.
