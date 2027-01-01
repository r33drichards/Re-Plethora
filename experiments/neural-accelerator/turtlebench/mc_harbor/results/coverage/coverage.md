# Minecraft coverage by original Harbor task

The V3 policy passed **308/318** distinct evaluations from 25 original folders. Counting every occurrence in source order gives 726/750. The archive reuses 432 results across repeated cases.

The construction comparison adds three fresh sessions. The onboard fuel run adds one. Together the ledgers cover **322 distinct Minecraft sessions**.

| Source | Policy | Passed | Cases | Reused |
| --- | --- | ---: | ---: | ---: |
| `tasks/beacon` | v3 | 6 | 6 | 0 |
| `tasks/blocked` | v3 | 6 | 6 | 0 |
| `tasks/bridge` | v3 | 4 | 6 | 0 |
| `tasks/carrots` | v3 | 6 | 6 | 0 |
| `tasks/column` | v3 | 6 | 6 | 0 |
| `tasks/delivery` | v3 | 6 | 6 | 0 |
| `tasks/fuel` | v3 | 6 | 6 | 0 |
| `tasks/fuel-return` | v3 | 6 | 6 | 0 |
| `tasks/ore` | v3 | 6 | 6 | 0 |
| `tasks/pickup` | v3 | 6 | 6 | 0 |
| `tasks/repair` | v3 | 6 | 6 | 0 |
| `tasks/sort` | v3 | 6 | 6 | 0 |
| `tasks/stairs` | v3 | 6 | 6 | 0 |
| `tasks/timber` | v3 | 6 | 6 | 0 |
| `tasks/tree` | v3 | 4 | 6 | 0 |
| `tasks/tunnel` | v3 | 6 | 6 | 0 |
| `tasks/wheat` | v3 | 6 | 6 | 0 |
| `follow_tasks/repeat` | v3 | 98 | 102 | 102 |
| `follow_tasks/blind` | v3 | 99 | 102 | 0 |
| `follow_tasks/intent` | v3 | 33 | 36 | 18 |
| `follow_tasks/reserve` | v3 | 36 | 36 | 0 |
| `range_tasks/fuel-sweep` | v3 | 12 | 12 | 12 |
| `range_tasks/fuel-transfer` | v3 | 24 | 24 | 24 |
| `cal_tasks/review` | v3 | 266 | 276 | 276 |
| `cal_tasks/stress` | v3 | 60 | 60 | 0 |
| `beacon/construction` | reference | 1 | 1 | 0 |
| `beacon/construction` | v3 | 0 | 1 | 0 |
| `beacon/construction` | specialist | 1 | 1 | 0 |
| `harbor_onboard/tasks/return-for-coal` | onboard | 1 | 1 | 0 |

## Reading the counts

Each row in the [case map](coverage.csv) points to the archive and turtle session. The [JSON](coverage.json) includes the exact instructions and action lists. The [manifest](manifest.json) records SHA-256 hashes of source tasks, evidence and reports.

Matching requires the same profile, family, instruction, initial world, inventory, fuel, budget, allowed edits, objective and fuel accounting rule. A source ID may differ. The first occurrence counts once. Later occurrences inherit its actual live outcome. For example, the fuel sweep at 11 fuel used a fresh session because it allows a flexible turnaround, while the original fuel-return task fixes the final fuel level.

The live verifier checks the original target world against server observations and CC receipts. It compares inventory totals by item and checks the selected slot separately. Random vanilla copper and crop yields can exceed the original minimum. Flexible cases require one coal exactly when starting fuel is below the tunnel length. The selected, remaining and two extra Harbor batches ran the V3 policy. The construction reference is scripted and the specialist is a separate model. Only the onboard task runs inference on the turtle. Elapsed times from differently paced GameTest servers are recorded separately in the case map. The tick_ms column gives the configured minimum tick interval. Host policy elapsed_ms excludes setup and settling. Onboard elapsed_ms runs from Lua startup through stop.

## Failures

- `test-bridge-04` (v3, fresh/152) — unauthorized edit at 4, unauthorized edit at 7, pos, fuel, blocks
- `test-bridge-05` (v3, fresh/153) — unauthorized edit at 4, unauthorized edit at 7, unauthorized edit at 10, pos, fuel, blocks
- `test-tree-04` (v3, fresh/162) — pos, fuel, loose items, inventory jungle_log
- `test-tree-05` (v3, fresh/163) — pos, fuel, loose items, inventory acacia_log
- `blind-stairs-01-stairs` (v3, fast2/119) — pos, fuel, blocks, inventory glass
- `blind-stairs-03-stairs` (v3, fast2/120) — pos, fuel, blocks, inventory polished_andesite
- `blind-stairs-05-stairs` (v3, fast2/121) — pos, fuel, blocks, inventory spruce_planks
- `intent-bridge-01-stairs` (v3, fast2/155) — unauthorized edit at 3, unauthorized edit at 5, pos, fuel, blocks
- `intent-bridge-03-stairs` (v3, fast2/156) — unauthorized edit at 3, pos, fuel, blocks
- `intent-bridge-05-stairs` (v3, fast2/157) — unauthorized edit at 3, unauthorized edit at 5, unauthorized edit at 7, pos, fuel, blocks
- `beacon-build-00` (v3, fresh/102) — expected exactly ten placements, pos, facing, inventory, wrong base, beacon or surrounding terrain, missing center beacon
