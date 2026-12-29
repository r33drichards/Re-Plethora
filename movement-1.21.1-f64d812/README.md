# Shulker teleportation and Ender Dragon flight

[Watch both clips](./shulker-and-dragon.mp4?raw=true) · [97 GameTest results](./results.xml) · [PR #2](https://github.com/r33drichards/Re-Plethora/pull/2)

Recorded on a local Minecraft Java 1.21.1 server running [Re-Plethora f64d812](https://github.com/r33drichards/Re-Plethora/commit/f64d8124b27789622515880c6619ff4118ed61e1). A player equips the mob with a neural interface containing a kinetic augment. The computer calls `disableAI()`, turns the mob, then requests a relative move. The camera pulls back before the move. The numbers show the server's sampled position relative to the last sample before the command.

| Mob | Command | Result | Evidence |
| --- | --- | --- | --- |
| [Shulker](./shulker.mp4?raw=true) | `n.walk(5, 0, 0)` | Teleported five blocks east and immediately reported idle | [Lua](./shulker.lua) · [CSV](./shulker.csv) |
| [Ender Dragon](./ender_dragon.mp4?raw=true) | `n.walk(6, 3, 0)` | Flew six blocks east and three up, then hovered | [Lua](./ender_dragon.lua) · [CSV](./ender_dragon.csv) |

The [integration suite](https://github.com/r33drichards/Re-Plethora/blob/7d580829376c2bdc4a2ae90697367d4827a6a82e/src/gametest/kotlin/io/sc3/plethora/test/MobMovementTest.kt) runs on the headless Fabric GameTest server. Run `./gradlew runGameTest` with JDK 25 for Gradle and JDK 21 for Minecraft. All 97 tests passed on three successive runs. The XML file contains the last run.

![Gameplay with Lua commands and server coordinates](./preview.gif)
