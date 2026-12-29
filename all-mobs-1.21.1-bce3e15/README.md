# Neural interfaces on 82 vanilla mob types

[Full video](./recording.mp4?raw=true) · [Results CSV](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/results.csv) · [Follow-up CSV](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/follow-up.csv) · [Lua program](./probe.lua) · [PR #2](https://github.com/r33drichards/Re-Plethora/pull/2)

Tested [Re-Plethora bce3e15](https://github.com/r33drichards/Re-Plethora/commit/bce3e15e2d1c43f065764cf3e8a469cc8b5e57e1) on a dedicated Minecraft Java **1.21.1** server with Fabric Loader 0.18.2, Fabric API 0.116.18 and CC:Tweaked 1.123.0. These results cover the mod and its dependencies in a local flat world.

The video starts with a Survival walkthrough on a horse. At 00:40 the individual Creative tests begin. Choose a chapter in the full recording or select a mob below for a separate MP4.

## How to read the measurements

The client right-clicked each mob with its own interface and kinetic augment, then moved back to show the route. The server checked the equipped stack and recorded the mob’s position. Each computer logged the result of the same startup program. The list covers all 82 vanilla mob types in the 1.21.1 client and server registries, with one representative per type.

Each program calls `disableAI()`, faces east with `look(-90, 0)`, then requests `walk(5, 0, 0)`. **All 82 ran Lua. 80 started a path.** A successful call starts navigation. Mobs may stop short, overshoot or still be moving when the clip ends. ΔX measures the change in X on the server, including drift or independent motion.

- The Shulker and Ender Dragon do not follow walking paths. The dragon’s own flight still changes its position.
- The seated fox accepted the path but stayed put. A [standing fox at night](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/fox-standing.mp4) moved 4.85 blocks east.
- The Phantom’s independent flight [interfered with the original test](https://raw.githubusercontent.com/r33drichards/Re-Plethora/19edefba4308186849f3b43f3a2f2e8092a0d8e2/all-mobs-1.21.1-25e450c/clips/phantom.mp4). This build stops that steering during neural control. The Phantom moved exactly five blocks east in the new run.

## Individual videos

| Chapter | Mob · MP4 | Walk result | ΔX in blocks |
| --- | --- | --- | ---: |
| 00:40 | [Allay](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/allay.mp4) | Path started | +5.287 |
| 00:46 | [Armadillo](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/armadillo.mp4) | Path started | +4.727 |
| 00:55 | [Axolotl](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/axolotl.mp4) | Path started | +8.721 |
| 01:01 | [Bat](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/bat.mp4) | Path started | +6.308 |
| 01:07 | [Bee](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/bee.mp4) | Path started | +5.469 |
| 01:13 | [Blaze](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/blaze.mp4) | Path started | +4.792 |
| 01:19 | [Bogged](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/bogged.mp4) | Path started | +4.718 |
| 01:25 | [Breeze](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/breeze.mp4) | Path started | +5.993 |
| 01:31 | [Camel](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/camel.mp4) | Path started | +2.142 |
| 01:40 | [Cat](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/cat.mp4) | Path started | +4.851 |
| 01:46 | [Cave Spider](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/cave_spider.mp4) | Path started | +4.851 |
| 01:52 | [Chicken](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/chicken.mp4) | Path started | +4.718 |
| 01:58 | [Cod](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/cod.mp4) | Path started | +3.501 |
| 02:04 | [Cow](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/cow.mp4) | Path started | +4.658 |
| 02:10 | [Creeper](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/creeper.mp4) | Path started | +4.718 |
| 02:16 | [Dolphin](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/dolphin.mp4) | Path started | +6.682 |
| 02:22 | [Donkey](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/donkey.mp4) | Path started | +4.343 |
| 02:28 | [Drowned](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/drowned.mp4) | Path started | +4.792 |
| 02:34 | [Elder Guardian](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/elder_guardian.mp4) | Path started | +5.918 |
| 02:40 | [Ender Dragon](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/ender_dragon.mp4) | Walk unsupported | +0.450 |
| 02:46 | [Enderman](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/enderman.mp4) | Path started | +4.851 |
| 02:52 | [Endermite](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/endermite.mp4) | Path started | +4.718 |
| 02:58 | [Evoker](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/evoker.mp4) | Path started | +5.391 |
| 03:04 | [Fox](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/fox.mp4) | Path started | +0.000 |
| 03:10 | [Frog](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/frog.mp4) | Path started | +2.672 |
| 03:19 | [Ghast](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/ghast.mp4) | Path started | +4.991 |
| 03:25 | [Giant](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/giant.mp4) | Path started | +4.111 |
| 03:31 | [Glow Squid](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/glow_squid.mp4) | Path started | +5.000 |
| 03:37 | [Goat](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/goat.mp4) | Path started | +4.658 |
| 03:43 | [Guardian](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/guardian.mp4) | Path started | +7.793 |
| 03:49 | [Hoglin](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/hoglin.mp4) | Path started | +4.608 |
| 03:55 | [Horse](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/horse.mp4) | Path started | +4.082 |
| 04:01 | [Husk](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/husk.mp4) | Path started | +4.792 |
| 04:07 | [Illusioner](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/illusioner.mp4) | Path started | +5.391 |
| 04:13 | [Iron Golem](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/iron_golem.mp4) | Path started | +4.279 |
| 04:19 | [Llama](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/llama.mp4) | Path started | +4.482 |
| 04:25 | [Magma Cube](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/magma_cube.mp4) | Path started | +2.316 |
| 04:34 | [Mooshroom](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/mooshroom.mp4) | Path started | +4.658 |
| 04:40 | [Mule](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/mule.mp4) | Path started | +4.362 |
| 04:46 | [Ocelot](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/ocelot.mp4) | Path started | +4.845 |
| 04:52 | [Panda](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/panda.mp4) | Path started | +4.416 |
| 05:01 | [Parrot](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/parrot.mp4) | Path started | +5.057 |
| 05:07 | [Phantom](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/phantom.mp4) | Path started | +5.000 |
| 05:13 | [Pig](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/pig.mp4) | Path started | +4.718 |
| 05:19 | [Piglin](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/piglin.mp4) | Path started | +5.020 |
| 05:25 | [Piglin Brute](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/piglin_brute.mp4) | Path started | +5.020 |
| 05:31 | [Pillager](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/pillager.mp4) | Path started | +5.020 |
| 05:37 | [Polar Bear](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/polar_bear.mp4) | Path started | +4.536 |
| 05:43 | [Pufferfish](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/pufferfish.mp4) | Path started | +3.570 |
| 05:49 | [Rabbit](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/rabbit.mp4) | Path started | +4.500 |
| 05:55 | [Ravager](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/ravager.mp4) | Path started | +4.424 |
| 06:01 | [Salmon](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/salmon.mp4) | Path started | +3.570 |
| 06:07 | [Sheep](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/sheep.mp4) | Path started | +4.792 |
| 06:13 | [Shulker](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/shulker.mp4) | Walk unsupported | +0.000 |
| 06:19 | [Silverfish](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/silverfish.mp4) | Path started | +4.718 |
| 06:25 | [Skeleton](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/skeleton.mp4) | Path started | +4.718 |
| 06:31 | [Skeleton Horse](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/skeleton_horse.mp4) | Path started | +4.441 |
| 06:37 | [Slime](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/slime.mp4) | Path started | +5.626 |
| 06:46 | [Sniffer](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/sniffer.mp4) | Path started | +2.685 |
| 06:55 | [Snow Golem](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/snow_golem.mp4) | Path started | +4.744 |
| 07:01 | [Spider](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/spider.mp4) | Path started | +4.608 |
| 07:07 | [Squid](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/squid.mp4) | Path started | +5.000 |
| 07:13 | [Stray](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/stray.mp4) | Path started | +4.718 |
| 07:19 | [Strider](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/strider.mp4) | Path started | +3.594 |
| 07:28 | [Tadpole](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/tadpole.mp4) | Path started | +5.041 |
| 07:34 | [Trader Llama](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/trader_llama.mp4) | Path started | +4.482 |
| 07:40 | [Tropical Fish](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/tropical_fish.mp4) | Path started | +3.570 |
| 07:46 | [Turtle](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/turtle.mp4) | Path started | +1.813 |
| 07:55 | [Vex](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/vex.mp4) | Path started | +5.000 |
| 08:01 | [Villager](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/villager.mp4) | Path started | +5.391 |
| 08:07 | [Vindicator](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/vindicator.mp4) | Path started | +5.020 |
| 08:13 | [Wandering Trader](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/wandering_trader.mp4) | Path started | +6.341 |
| 08:19 | [Warden](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/warden.mp4) | Path started | +4.851 |
| 08:25 | [Witch](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/witch.mp4) | Path started | +4.718 |
| 08:31 | [Wither](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/wither.mp4) | Path started | +5.493 |
| 08:37 | [Wither Skeleton](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/wither_skeleton.mp4) | Path started | +4.853 |
| 08:43 | [Wolf](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/wolf.mp4) | Path started | +4.851 |
| 08:49 | [Zoglin](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/zoglin.mp4) | Path started | +4.608 |
| 08:55 | [Zombie](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/zombie.mp4) | Path started | +4.792 |
| 09:01 | [Zombie Horse](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/zombie_horse.mp4) | Path started | +4.441 |
| 09:07 | [Zombie Villager](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/zombie_villager.mp4) | Path started | +4.792 |
| 09:13 | [Zombified Piglin](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/clips/zombified_piglin.mp4) | Path started | +4.792 |

[Standing fox retest](https://raw.githubusercontent.com/r33drichards/Re-Plethora/9c466f3da180e9553f055b79c024466770667107/all-mobs-1.21.1-bce3e15/fox-standing.mp4) follows the alphabetical chapters.
