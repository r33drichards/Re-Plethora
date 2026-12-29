# Neural interfaces on 79 vanilla mobs

[Watch the full recording](./recording.mp4) · [Download the results](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/results.csv) · [Read the Lua test](./probe.lua) · [PR #1](https://github.com/r33drichards/Re-Plethora/pull/1)

Tested [09050d2](https://github.com/r33drichards/Re-Plethora/commit/09050d2f1633550fd23be4fb71cf7638b8240f1b) on a local Fabric dedicated server running Minecraft Java **1.20.1**. The current ReconnectedCC pack uses 1.21.1, which this run does not cover.

The recording opens with a Survival walkthrough on a horse. At 00:40 the individual tests begin in alphabetical order. Select a mob below for its own MP4 or use the chapter times in the full recording.

## What the tests show

All 79 vanilla mob types equipped a neural interface and ran the Lua program. **77 started a path.** The Shulker and Ender Dragon reported `This mob does not follow paths`. The Ghast, Vex, Squid and Glow Squid each moved exactly five blocks east in this run.

The automated Creative tests use one example per mob type, including command-only mobs. Variants share a type. For each test the client right-clicked the mob with a fresh interface containing a kinetic augment and the same startup program. The camera then moved back to show the route. The server confirmed the item in the head slot and the computer wrote its own Lua report.

The script calls `disableAI()`, faces east with `look(-90, 0)`, then calls `walk(5, 0, 0)`. **Path started** means the call succeeded. Mobs can stop short, overshoot or still be moving at the end of a clip. ΔX is the change in the server's X coordinate from just before the request to the final sample. It includes drift and independent movement, including the dragon's own flight.

## Individual recordings

| Chapter | Mob · MP4 | Walk result | ΔX in blocks |
| --- | --- | --- | ---: |
| 00:40 | [Allay](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/allay.mp4) | Path started | +5.137 |
| 00:46 | [Axolotl](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/axolotl.mp4) | Path started | +8.534 |
| 00:52 | [Bat](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/bat.mp4) | Path started | +6.224 |
| 00:58 | [Bee](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/bee.mp4) | Path started | +6.166 |
| 01:04 | [Blaze](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/blaze.mp4) | Path started | +4.792 |
| 01:10 | [Camel](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/camel.mp4) | Path started | +2.134 |
| 01:19 | [Cat](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/cat.mp4) | Path started | +4.851 |
| 01:25 | [Cave Spider](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/cave_spider.mp4) | Path started | +4.851 |
| 01:31 | [Chicken](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/chicken.mp4) | Path started | +4.718 |
| 01:37 | [Cod](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/cod.mp4) | Path started | +3.501 |
| 01:43 | [Cow](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/cow.mp4) | Path started | +4.658 |
| 01:49 | [Creeper](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/creeper.mp4) | Path started | +4.718 |
| 01:55 | [Dolphin](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/dolphin.mp4) | Path started | +6.643 |
| 02:01 | [Donkey](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/donkey.mp4) | Path started | +4.362 |
| 02:07 | [Drowned](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/drowned.mp4) | Path started | +4.792 |
| 02:13 | [Elder Guardian](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/elder_guardian.mp4) | Path started | +5.744 |
| 02:19 | [Ender Dragon](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/ender_dragon.mp4) | Walk unsupported | +0.232 |
| 02:25 | [Enderman](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/enderman.mp4) | Path started | +4.851 |
| 02:31 | [Endermite](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/endermite.mp4) | Path started | +4.718 |
| 02:37 | [Evoker](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/evoker.mp4) | Path started | +5.391 |
| 02:43 | [Fox](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/fox.mp4) | Path started | +4.851 |
| 02:49 | [Frog](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/frog.mp4) | Path started | +2.672 |
| 02:58 | [Ghast](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/ghast.mp4) | Path started | +5.000 |
| 03:04 | [Giant](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/giant.mp4) | Path started | +4.111 |
| 03:10 | [Glow Squid](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/glow_squid.mp4) | Path started | +5.000 |
| 03:16 | [Goat](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/goat.mp4) | Path started | +4.658 |
| 03:22 | [Guardian](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/guardian.mp4) | Path started | +7.795 |
| 03:28 | [Hoglin](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/hoglin.mp4) | Path started | +4.608 |
| 03:34 | [Horse](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/horse.mp4) | Path started | +4.428 |
| 03:40 | [Husk](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/husk.mp4) | Path started | +4.792 |
| 03:46 | [Illusioner](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/illusioner.mp4) | Path started | +5.391 |
| 03:52 | [Iron Golem](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/iron_golem.mp4) | Path started | +4.536 |
| 03:58 | [Llama](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/llama.mp4) | Path started | +4.416 |
| 04:04 | [Magma Cube](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/magma_cube.mp4) | Path started | +2.198 |
| 04:13 | [Mooshroom](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/mooshroom.mp4) | Path started | +4.658 |
| 04:19 | [Mule](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/mule.mp4) | Path started | +4.362 |
| 04:25 | [Ocelot](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/ocelot.mp4) | Path started | +4.851 |
| 04:31 | [Panda](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/panda.mp4) | Path started | +4.416 |
| 04:40 | [Parrot](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/parrot.mp4) | Path started | +5.352 |
| 04:46 | [Phantom](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/phantom.mp4) | Path started | +6.770 |
| 04:52 | [Pig](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/pig.mp4) | Path started | +4.718 |
| 04:58 | [Piglin](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/piglin.mp4) | Path started | +5.020 |
| 05:04 | [Piglin Brute](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/piglin_brute.mp4) | Path started | +5.020 |
| 05:10 | [Pillager](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/pillager.mp4) | Path started | +5.020 |
| 05:16 | [Polar Bear](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/polar_bear.mp4) | Path started | +4.536 |
| 05:22 | [Pufferfish](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/pufferfish.mp4) | Path started | +3.501 |
| 05:28 | [Rabbit](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/rabbit.mp4) | Path started | +4.524 |
| 05:34 | [Ravager](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/ravager.mp4) | Path started | +4.424 |
| 05:40 | [Salmon](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/salmon.mp4) | Path started | +3.570 |
| 05:46 | [Sheep](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/sheep.mp4) | Path started | +4.792 |
| 05:52 | [Shulker](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/shulker.mp4) | Walk unsupported | +0.000 |
| 05:58 | [Silverfish](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/silverfish.mp4) | Path started | +4.718 |
| 06:04 | [Skeleton](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/skeleton.mp4) | Path started | +4.718 |
| 06:10 | [Skeleton Horse](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/skeleton_horse.mp4) | Path started | +4.441 |
| 06:16 | [Slime](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/slime.mp4) | Path started | +5.671 |
| 06:25 | [Sniffer](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/sniffer.mp4) | Path started | +2.642 |
| 06:34 | [Snow Golem](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/snow_golem.mp4) | Path started | +4.744 |
| 06:40 | [Spider](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/spider.mp4) | Path started | +4.608 |
| 06:46 | [Squid](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/squid.mp4) | Path started | +5.000 |
| 06:52 | [Stray](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/stray.mp4) | Path started | +4.718 |
| 06:58 | [Strider](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/strider.mp4) | Path started | +3.594 |
| 07:07 | [Tadpole](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/tadpole.mp4) | Path started | +5.115 |
| 07:13 | [Trader Llama](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/trader_llama.mp4) | Path started | +4.416 |
| 07:19 | [Tropical Fish](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/tropical_fish.mp4) | Path started | +3.433 |
| 07:25 | [Turtle](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/turtle.mp4) | Path started | +1.813 |
| 07:34 | [Vex](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/vex.mp4) | Path started | +5.000 |
| 07:40 | [Villager](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/villager.mp4) | Path started | +5.391 |
| 07:46 | [Vindicator](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/vindicator.mp4) | Path started | +5.020 |
| 07:52 | [Wandering Trader](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/wandering_trader.mp4) | Path started | +6.341 |
| 07:58 | [Warden](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/warden.mp4) | Path started | +4.851 |
| 08:04 | [Witch](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/witch.mp4) | Path started | +4.718 |
| 08:10 | [Wither](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/wither.mp4) | Path started | +5.493 |
| 08:16 | [Wither Skeleton](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/wither_skeleton.mp4) | Path started | +4.853 |
| 08:22 | [Wolf](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/wolf.mp4) | Path started | +4.851 |
| 08:28 | [Zoglin](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/zoglin.mp4) | Path started | +4.608 |
| 08:34 | [Zombie](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/zombie.mp4) | Path started | +4.792 |
| 08:40 | [Zombie Horse](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/zombie_horse.mp4) | Path started | +4.441 |
| 08:46 | [Zombie Villager](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/zombie_villager.mp4) | Path started | +4.792 |
| 08:52 | [Zombified Piglin](https://raw.githubusercontent.com/r33drichards/Re-Plethora/115b83cef71bca0c93f06fec3b3f277979e2a4c4/all-mobs-09050d2/clips/zombified_piglin.mp4) | Path started | +4.792 |
