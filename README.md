# Mob neural interfaces on Minecraft 1.20.1

[Full recording](mob-neural-interfaces.mp4) · [Per-mob results](mob-test-results.csv) · [Source commit](https://github.com/r33drichards/Re-Plethora/commit/9877ff345357b885846299fc3e87624c1b6335e4) · [Pull request](https://github.com/r33drichards/Re-Plethora/pull/1)

The client and a separate localhost server ran the same packaged mod with Fabric Loader 0.18.2, Fabric API 0.92.6, CC Tweaked 1.117.0 and Trinkets 3.7.2. The video is silent. The GIF speeds up the horse segment for the PR preview.

## Horse in Survival

The server supplied the player with each item using the commands below. The lens appears after the first right-click. The player opens the terminal with the connector, inserts the augment in the module screen, then runs Lua and closes the screen.

```mcfunction
give @p plethora:neural_interface
give @p plethora:neural_connector
give @p plethora:module_kinetic
```

```lua
n = peripheral.wrap("back")
n.disableAI()
sleep(2)
n.walk(6, 0, 0)
```

The horse started at X = −2.50 and stopped at X = +3.02. Slowness kept it in place for setup and was removed before the walk. The camera moves back to show the path. To hand control back, call `n.enableAI()`.

## All vanilla mob types

Each of the 79 concrete vanilla `MobEntity` types in Java 1.20.1 gets an individual trial. The player and armor stand are outside that class. Variants such as colors share one type. The test includes command-only mobs and both bosses. It uses a flat arena, a water tank for aquatic mobs, disabled mob griefing and a hovering Ender Dragon in the Overworld.

1. Summon one mob. Give the Creative player an interface containing a kinetic augment and a distinct computer ID. Preload [walk.lua](walk.lua) as `startup.lua` on that computer.
2. Clear the setup-only `NoAI` flag before the right-click. Use the client to equip the item. Check the server's `ArmorItems[3]` and the computer's `report` file. Each clip shows a close-up followed by a wider camera angle.
3. Read `Pos` on the server before attachment and near the end of the four-second recording. The observation window includes startup and about two seconds of movement. The camera changes position during the trial. No command moves the mob during measurement.
4. Repeat separately with [launch.lua](launch.lua) on the ghast, glow squid, squid and vex. These use new computers and new mobs.
5. Repeat the original walk on a fresh camel, magma cube, slime and turtle with a five-second longer observation window. The final totals count the first 79 trials only.

## Reading the results

- **NI** means the server found the neural interface in the head slot. The Lua probe records `ready` after `disableAI()` returns.
- **WALK** means the path request succeeded. The table also reports what `isWalking()` returned immediately afterwards.
- **NO PATH** means the navigation system found no usable route in this arena. **NO WALK** indicates a species that does not use walking paths.
- **LAUNCH** means the kinetic impulse call returned. Special movement can reduce or override it.
- **X** is the observed change along the east-west axis in blocks. Positive values are east. This includes independent motion and is not a test of arrival. The CSV uses coordinates rounded to three decimal places.

The probes leave the computer in control for the duration of the trial. To repeat manually, use a clean computer, run either script from the terminal and call `peripheral.wrap("back").enableAI()` when done. The CSV gives clip start times in minutes and seconds. Multiple mobs share a timestamp in the four-way comparison.
