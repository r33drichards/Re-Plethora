# Raw TACT test records

Open [the model context viewer](comparison/index.html) locally. Choose a run and step to see the raw input and response, token IDs, sensor rows, omissions and validation result. For a completed delivery open [the original route](telemetry.html) or [the fully traced repeat](traced/telemetry.html).

| Directory | Trial |
| --- | --- |
| Current directory | Original 201.692 s harvest. The 39 tree drops went straight into the turtle. |
| `with-drop/` | 230.944 s harvest with an extra loose apple. |
| `traced/` | 271.727 s harvest with an extra loose apple. See `commands.jsonl`, `sensors.jsonl`, and their CSV exports. |
| `primitive/` | TACT asked to choose single CC actions. All three proposals failed validation. |
| `compact/` | Shorter tool definitions and observations. All three proposals failed validation. |
| `comparison/` | Both primitive runs together. `predictions.csv` has the inputs and outputs. `sensors.csv` marks which rows the model saw. |
| `tuning/` | One-example, offline final normalization gain update and six instruction probes. No tuned model was deployed. |
| `positive/` | Separate diagnostic with two known stacks and no tree. The six TACT suggestions were rejected. The Lua pickup diagnostic succeeded. |

The server logs, turtle logs, time series and scene CSVs are direct records. Files under `audit/`, the HTML viewers, comparison tables, screenshots and `traced/demonstrations.jsonl` are derived from those records. The .log files for harvest and primitive experiments use JSON Lines. The GameTest XML correctly records a failed harvest on both primitive trials. "Pass" in a replay audit checks agreement with the reference model, regardless of task outcome.

In the traced repeat, `commands.jsonl` timestamps are UTC milliseconds. Its CSV uses milliseconds since program start. The sensor origin is an absolute block position. Directions and offsets use the world axes. The demonstration file links each of 486 successful primitive actions to the latest earlier observations using 1-based line numbers, including age and the number of intervening actions. Only 14 actions immediately followed both readings without another action in between. All harvests used feature seed 42. The apple is separate from the tree yield.

The successful controller received a high-level plan once at the dock and used Lua for navigation. Its individual commands are demonstrations. The primitive tests are the actual step-by-step TACT predictions. The raw files are retained even for failures.
