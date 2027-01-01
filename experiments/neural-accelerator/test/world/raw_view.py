#!/usr/bin/env python3
"""Build a self-contained TACT step viewer, plus four CSV files, from saved logs."""
import argparse
import csv
import json
from pathlib import Path

TOKENIZER = Path(__file__).resolve().parents[2] / "floppy/model/tokenizer.bin"


def vocabulary(path):
    """Read the actual floppy tokenizer, if available, to show what IDs encode."""
    if not path.is_file():
        return None
    vocab = []
    data = path.read_bytes()
    offset = 0
    while offset < len(data):
        end = offset + 1 + data[offset]
        vocab.append(data[offset+1:end])
        offset = end
    if offset != len(data) or len(vocab) != 4096:
        raise ValueError(f"Unexpected tokenizer format in {path}")
    return vocab


def decode(vocab, ids):
    if vocab is None or not ids:
        return None
    parts = (bytes([i - 8]) if 8 <= i < 264 else vocab[i] for i in ids if i >= 4)
    return b"".join(parts).decode("utf-8", "replace").replace("▁", " ").removeprefix(" ")


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def lines(path):
    for line, text in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if text.strip():
            yield line, text, json.loads(text)


def write_csv(path, header, rows):
    def cell(v):
        return compact(v) if isinstance(v, (bool, dict, list)) else v

    with path.open("w", encoding="utf-8", newline="") as out:
        table = csv.writer(out)
        table.writerow(header.split())
        table.writerows([cell(x) for x in row] for row in rows)


TREE = {"minecraft:" + name for name in (
    "mangrove_roots", "muddy_mangrove_roots", "mangrove_log", "mangrove_leaves",
    "mangrove_propagule", "vine", "moss_carpet",
)}


def annotate(kind, rows, request, brief):
    """Match the exact strings in the request, then explain primitive.lua's selection."""
    def text(r):
        item = f" {r['item']} {r['count']}" if r.get("item") else ""
        return f"{r['name']} {int(r['x'])},{int(r['y'])},{int(r['z'])}{item}"

    def rank(i):
        coords = [rows[i][k] for k in "xyz"]
        return (sum(map(abs, coords)), *coords)

    if not request:
        return [[False, "No prediction"] for _ in rows]
    labels = {}
    ordered = sorted(range(len(rows)), key=rank)
    if kind == "scan":
        targets = [(TREE, "nearest tree part"), ({"minecraft:chest"}, "nearest chest")]
        if not brief:
            targets.append(({"minecraft:mangrove_log"}, "nearest log"))
        for names, label in targets:
            first = next((i for i in ordered if rows[i]["name"] in names), None)
            if first is not None:
                labels.setdefault(first, label)
        if not brief:
            for i in ordered[:5]:
                labels.setdefault(i, "nearest five")
        sent = request.partition("\nBlocks:\n")[2].splitlines()
        reason = "compact selection" if brief else "outside nearest five"
    else:
        if rows:
            labels[ordered[0]] = "nearest entity"
        entity = request.partition("Entities: [")[2].partition("]")[0]
        sent = [entity] if entity else []
        reason = "only nearest entity sent"
    candidates = [text(rows[i]) for i in labels]
    matches_policy = bool(sent) and candidates[:len(sent)] == sent
    results = []
    for i, row in enumerate(rows):
        included = text(row) in sent
        if included:
            sent.remove(text(row))
        if not matches_policy:
            label = "in request" if included else "not in request"
        elif included:
            label = labels.get(i, "in request")
        elif i in labels and not brief:
            label = "trimmed for token limit"
        else:
            label = reason
        results.append([included, label])
    return results


def analyze(folder, label, vocab, tables):
    local_file = folder / "primitive.log"
    if not local_file.exists():
        local_file = folder / "world/computercraft/computer/42/primitive.log"
    primitive = list(lines(local_file))
    sensors = list(lines(folder / "sensors.jsonl"))
    if not primitive:
        raise ValueError(f"No events in {folder}/primitive.log")
    times = [row["utc_ms"] for _, _, row in primitive]
    start = times[0] - primitive[0][2].get("ms", 0)
    notes = []
    per_step = {}
    events = []
    bound = {}
    schema_at = {}
    for line, text, row in primitive:
        step = row.get("step", 0)
        if row["event"] == "bound":
            bound = row
        if row["event"] == "prediction":
            schema_at[line] = bound
        per_step.setdefault(step, []).append((line, row))
        events.append(dict(src="primitive.log", line=line, step=step, event=row["event"],
                           utc=row["utc_ms"], ms=row.get("ms", row["utc_ms"] - start), text=text))
    # Detect the compact variant by the bound tools, not the folder name.
    schema = bound.get("schema", "")
    brief = bool(schema and "forward()" in schema and "//" not in schema)
    readings = {}
    counts = {"scan": 0, "sense": 0}
    for line, text, row in sensors:
        kind = row["type"]
        counts[kind] += 1
        step = row.get("step", counts[kind])
        rows = row["rows"] or []  # Lua may encode an empty table as {}.
        if not isinstance(rows, list):
            raise ValueError(f"Expected an array at {label}/sensors.jsonl line {line}")
        stamp = row["utc_ms"]
        origin = row["origin"]
        if len(origin) != 3:
            raise ValueError(f"Bad origin in {label}/sensors.jsonl line {line}")
        request = next((r.get("request") for _,r in per_step.get(step, []) if r["event"]=="prediction"), None)
        annotations = annotate(kind, rows, request, brief)
        readings.setdefault(step, []).append(dict(line=line, kind=kind, utc=stamp, text=text, labels=annotations))
        events.append(dict(src="sensors.jsonl", line=line, step=step, event=kind, utc=stamp,
                           ms=stamp-start, n=len(rows)))
        prefix = [label, step, line, stamp, stamp-start, kind, row.get("direction"), *origin]
        tables["readings"].append([*prefix, len(rows)])
        for index, reading in enumerate(rows, 1):
            offset = [reading[k] for k in "xyz"]
            location = [a+b for a,b in zip(origin, offset)]
            tables["sensors"].append([*prefix, index, *offset, *location,
                                      reading["name"], reading.get("item"), reading.get("count"),
                                      *annotations[index-1], reading])
    events.sort(key=lambda e: e["utc"])
    for event in events:
        tables["events"].append([label, event["step"], event["utc"], event["ms"], event["src"],
                                 event["line"], event["event"], event.get("n"), event.get("text")])
    steps = []
    for step in sorted(set(per_step) | set(readings)):
        group = per_step.get(step, [])
        scans = readings.get(step, [])
        predictions = [(line, row) for line,row in group if row["event"] == "prediction"]
        actions = [(line, row) for line,row in group if row["event"] == "action"]
        if not (predictions or actions or scans):
            continue
        warnings = []
        if [s["kind"] for s in scans] != ["scan", "sense"]:
            warnings.append("Expected one block scan followed by one entity read. Check source timestamps.")
        if predictions and scans and max(s["utc"] for s in scans) > predictions[0][1]["utc_ms"]+2:
            warnings.append("A sensor timestamp follows the prediction. Check the step assignment.")
        details = []
        for line, row in predictions:
            schema = schema_at[line]
            decoded = decode(vocab, row.get("input_ids"))
            generated = decode(vocab, row.get("output_ids"))
            raw = row.get("raw")
            if generated is not None and raw != generated:
                warnings.append("Output token IDs do not decode to the recorded response.")
            if decoded is not None and decoded != "<q>\n" + row["request"] + "\n":
                warnings.append("The recorded request and decoded input differ. Inspect the token IDs.")
            next_pred = min((n for n,_ in predictions if n > line), default=float("inf"))
            matches = [(n,a) for n,a in actions if line < n < next_pred]
            action_line, action = matches[0] if matches else (None, {})
            if len(matches) > 1:
                warnings.append("Multiple action records follow a single prediction. Check the event log.")
            details.append(dict(line=line, prediction=row, decoded=decoded, schema=schema,
                                action=action, action_line=action_line))
            tables["predictions"].append([label,step,line,row["utc_ms"],row.get("ms"),
                [s["line"] for s in scans],row.get("pos"),row.get("dir"),schema.get("schema"),
                schema.get("schema_ids"),row.get("request"),decoded,row.get("input_ids"),
                raw,row.get("output_ids"),row.get("inference_ms"),row.get("accepted"),
                row.get("reason"),action_line,action.get("action"),action.get("arguments"),
                action.get("ok"),action.get("deferred"),action.get("detail"),action.get("pos"),action.get("dir"),
                action.get("fuel"),action.get("inventory")])
        steps.append(dict(number=step, calls=details, sensors=scans, warnings=warnings))
    if not steps:
        notes.append("No sensor reads or model decisions were recorded.")
    if any(t2 < t1 for t1,t2 in zip(times, times[1:])):
        notes.append("The controller clock moved backwards. Source line numbers preserve the original order.")
    finish = next((row for _,_,row in reversed(primitive) if row["event"]=="finish"), {})
    return dict(name=label, brief=brief, steps=steps, events=events, notes=notes, finish=finish)


HEADERS = {
    "events": "run step utc_ms elapsed_ms source line event sensor_rows primitive_json",
    "predictions": ("run step line utc_ms elapsed_ms sensor_lines position direction schema schema_ids "
                    "request decoded_input input_ids raw output_ids inference_ms accepted reason "
                    "action_line action arguments ok deferred detail end_position end_direction fuel inventory"),
    "readings": "run step line utc_ms elapsed_ms type direction origin_x origin_y origin_z rows",
    "sensors": ("run step line utc_ms elapsed_ms type direction origin_x origin_y origin_z row dx dy dz "
                "world_x world_y world_z name item count in_request selection reading_json"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs="+", help="Directories containing primitive.log and sensors.jsonl")
    parser.add_argument("-o", "--output", type=Path, default=Path("raw-view"))
    parser.add_argument("--tokenizer", type=Path, default=TOKENIZER)
    args = parser.parse_args()
    tables = {name: [] for name in HEADERS}
    vocab = vocabulary(args.tokenizer)
    runs = []
    for index, path in enumerate(args.runs, 1):
        name = path.resolve().name
        if any(r["name"] == name for r in runs):
            name = f"{name} ({index})"
        runs.append(analyze(path, name, vocab, tables))
    args.output.mkdir(parents=True, exist_ok=True)
    for name, header in HEADERS.items():
        write_csv(args.output / f"{name}.csv", header, tables[name])
    # Logged strings are data, even when they contain HTML or code.
    payload = compact(runs).replace("<", r"\u003c")
    (args.output / "index.html").write_text(HTML.replace("%%DATA%%", payload), encoding="utf-8")
    print(args.output / "index.html", {name: len(table) for name, table in tables.items()})


HTML = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<title>TACT · Turtle decisions</title>
<style>
* { box-sizing:border-box }
:root { --teal:#086653; --ink:#182e35; --muted:#506367; --line:#d4dfd9; --paper:#f3f5ef; --soft:#e2f4eb; --rust:#9a3f20 }
body { margin:0; background:var(--paper); color:var(--ink); font:15px/1.5 system-ui,sans-serif; font-variant-numeric:tabular-nums }
main { max-width:1220px; margin:auto; padding:28px 30px 40px }
h1,h2,p,pre { margin:0 }
h1 { font:500 clamp(35px,5vw,50px)/1.2 Georgia,serif; letter-spacing:-.04em }
h2 { font-size:17px; font-weight:660; letter-spacing:-.02em }
label,button,select,input,summary,.small { font:550 13px/1.4 system-ui,sans-serif; color:var(--muted) }
button,select,input { background:white; padding:7px 12px; border:1px solid #bfcec7; border-radius:7px; min-width:0; max-width:100%; color:var(--ink) }
button,select,summary { cursor:pointer }
button:hover:not(:disabled),button[aria-pressed=true] { background:var(--soft); color:var(--teal); border-color:#98beaf }
button:disabled { opacity:.45; cursor:default }
:focus-visible { outline:3px solid #db9a25; outline-offset:2px }
header,.row,.spread { display:flex; flex-wrap:wrap; align-items:center; gap:8px }
header,.spread { justify-content:space-between }
header { margin:0 0 18px }
header .row { max-width:100% }
.eyebrow { text-transform:uppercase; font-size:11px; font-weight:750; color:var(--muted); letter-spacing:.14em }
#run button { text-align:left; font-weight:650 }
#run button small { display:block; font-weight:450; margin-top:2px; font-size:12px }
#run button[aria-pressed=true] { background:var(--teal); border-color:var(--teal); color:white }
#stop { border-top:1px solid #adbbb5; padding:14px 0; gap:10px }
#stop strong,.chip { background:#fbe6d8; color:var(--rust); padding:4px 9px; border-radius:5px; font:650 12px/1.4 system-ui,sans-serif }
#stop strong.ok,.chip.ok { background:#d9eee4; color:var(--teal) }
.panel { border:1px solid var(--line); border-radius:14px; background:white; margin-bottom:17px; overflow:hidden }
.bar { padding:14px 19px }
#path { display:flex; flex-wrap:wrap; gap:6px; padding:0 19px 15px }
#path button { font-size:13px; padding:5px 10px }
#path button[aria-pressed=true] { background:var(--teal); border-color:var(--teal); color:white }
#path .bad:not([aria-pressed=true]) { color:var(--rust) }
.split { display:grid; grid-template-columns:minmax(0,1.24fr) minmax(0,1fr); border-top:1px solid var(--line) }
.split article { padding:15px 19px; min-width:0 }
.split article:first-child { background:#f0f8f4 }
.split article+article { border-left:1px solid var(--line); background:#f2f6f9 }
pre,code,.mono { font:13px/1.54 ui-monospace,Consolas,monospace }
pre { white-space:pre-wrap; overflow-wrap:anywhere; margin:10px 0 }
details { border-top:1px solid var(--line) }
summary { padding:11px 19px; color:var(--teal); font-weight:650 }
details .body { padding:0 19px 9px }
details pre { margin-top:0; max-height:320px; overflow:auto }
#outcome { border-top:1px solid var(--line); padding-top:12px; margin-top:16px }
#outcome p { margin-top:6px; overflow-wrap:anywhere }
#notice { color:var(--rust); margin:0 0 12px }
#notice:empty { display:none }
#readings .bar p { margin-top:7px; max-width:950px; font-size:14px; color:var(--muted) }
.tools { padding:0 19px 12px }
#filter { min-width:165px; flex:1 }
.scroll { max-height:410px; overflow:auto; border-top:1px solid var(--line) }
table { width:100%; border-collapse:collapse; font-size:13px }
th,td { text-align:left; padding:6px 12px; white-space:nowrap; font-weight:450 }
th { background:#f4f6f3; color:var(--muted); font-weight:650; position:sticky; top:0; z-index:1 }
td { border-top:1px solid #e7eee8 }
th:first-child,td:first-child { padding-left:19px }
tr.shown { color:#09563f; background:#ebf7f1 }
td.name { font:13px ui-monospace,monospace }
td:last-child { padding-right:18px }
#events button { padding:3px 8px; font-size:12px }
#source { padding:12px 19px; background:#f6f8f7; border-top:1px solid var(--line) }
#source pre { max-height:300px; overflow:auto }
#source h2 { font-size:14px }
[hidden] { display:none!important }
footer p { margin:9px 0; color:var(--muted); font-size:13px }
@media(max-width:780px) {
  main { padding:15px 12px }
  .split { display:block }
  .split article+article { border-left:0; border-top:1px solid var(--line) }
  .bar,.split article { padding:12px }
  #path,.tools { padding:0 12px 12px }
  .row { max-width:100% }
  #reason { flex:1; min-width:150px }
}
</style>
</head>
<body>
<main>
<header>
  <div><div class="eyebrow">TACT &nbsp; / &nbsp; Minecraft &nbsp; / &nbsp; CC:Tweaked</div><h1>Turtle decisions</h1></div>
  <nav id="run" class="row" aria-label="Choose experiment"></nav>
</header>
<div id="stop" class="spread"><div class="row"><strong id="status"></strong><span id="reason"></span></div><span id="totals" class="small"></span></div>
<p id="notice" role="status"></p>
<section class="panel" id="decision">
  <div class="bar spread">
    <div class="row"><h2 id="stepTitle"></h2><span class="small" id="pose"></span></div>
    <div class="row"><button id="prev">← Previous</button><button id="next">Next →</button></div>
  </div>
  <nav id="path" aria-label="Select a step"></nav>
  <div class="split">
    <article><div class="spread"><h2>Exact request</h2><span class="small" id="budget"></span></div><pre id="prompt"></pre></article>
    <article><div class="spread"><h2>Raw model output</h2><span class="small" id="speed"></span></div>
      <pre id="output"></pre>
      <div id="outcome"><div class="row"><span id="result" class="chip"></span><b id="command"></b></div>
        <p id="detail"></p><p id="post" class="small"></p>
      </div>
    </article>
  </div>
  <details><summary id="schemaTitle">Tool schema</summary><div class="body"><pre id="schema"></pre></div></details>
  <details><summary>Decoded model input and token IDs</summary><div class="body"><pre id="tokens"></pre></div></details>
</section>
<section class="panel" id="readings">
  <div class="bar">
    <div class="spread"><h2>All sensor rows</h2><span class="small" id="counts"></span></div>
    <p id="selection"></p>
    <p class="small" id="origins"></p>
  </div>
  <div class="row tools">
    <select id="kind" aria-label="Sensor"><option value="">Both sensors</option><option value="scan">Blocks</option><option value="sense">Entities</option></select>
    <select id="include" aria-label="Request inclusion"><option value="">All rows</option><option value="yes">In request</option><option value="no">Omitted</option></select>
    <input type="search" id="filter" placeholder="Search name, coordinates or reason" aria-label="Search sensor rows">
    <span id="visible" class="small" aria-live="polite"></span>
  </div>
  <div class="scroll" id="sensorScroll">
    <table><thead><tr><th>Sensor</th><th>Row</th><th>Block or entity</th><th>Relative x, y, z</th><th>World x, y, z</th><th>Item</th><th>In request</th><th>Selection</th></tr></thead>
    <tbody id="rows"></tbody></table>
  </div>
  <details><summary>Original sensor JSON lines for this step</summary><div class="body"><pre id="raw"></pre></div></details>
</section>
<section class="panel">
  <div class="bar spread"><h2>Event log</h2><span class="small">Choose a source line to inspect its JSON</span></div>
  <div class="scroll"><table><thead><tr><th>Elapsed</th><th>UTC milliseconds</th><th>Step</th><th>Event</th><th>Observation or result</th><th>Source line</th></tr></thead><tbody id="events"></tbody></table></div>
  <div id="source" hidden><div class="spread"><h2 id="sourceTitle"></h2><button id="close">Close</button></div><pre id="line"></pre></div>
</section>
<footer>
  <div class="row"><button id="controller">Save primitive.log</button><button id="sensorLog">Save sensors.jsonl</button></div>
  <p>The controller uses dock-relative positions. Sensor offsets follow world axes from the turtle’s position. The scanner excludes air, dirt, grass blocks, bedrock and the turtle’s own block. The tables preserve the order within each read, including rows omitted from the request. An empty read still appears in the event log.</p>
  <p>The event log aligns the two files by UTC time. A step pairs the corresponding block and entity reads by order. Equal timestamps do not establish an order across files.</p>
</footer>
</main>
<script type="application/json" id="data">%%DATA%%</script>
<script>
'use strict';
const runs = JSON.parse(document.getElementById("data").textContent);
const el = id => document.getElementById(id);
const set = (id, text) => el(id).textContent = text ?? "";
function node(tag, text) {
  const x = document.createElement(tag);
  if (text !== undefined) x.textContent = text;
  return x;
}
function cells(tr, fields) {
  fields.forEach(field => tr.append(node("td", field ?? "—")));
}
function button(title, fn) {
  const b = node("button", title);
  b.onclick = fn;
  return b;
}
const seconds = ms => ms == null ? "—" : (ms/1000).toFixed(3) + " s";
const pose = x => x.pos ? "(" + x.pos.join(", ") + ") · " + ["south","west","north","east"][x.dir] : "";
const actionName = a => a.action ? a.action+"("+(a.arguments?.slot ?? "")+")" : "";
let run, selected, sensorRows, sources;
function changeRun(index) {
  run = runs[index];
  [...el("run").children].forEach((tab,i) => tab.setAttribute("aria-pressed",i===index));
  sources = new Map();
  run.steps.forEach(s => s.sensors.forEach(r => sources.set(r.line,r.text)));
  const total = type => run.events.filter(e => e.event===type).length;
  const f = run.finish;
  set("status", f.status || "Incomplete");
  el("status").className = f.status==="PASS" ? "ok" : "";
  set("reason", f.reason || "");
  set("totals",total("prediction")+" predictions · "+total("action")+" actions · "+seconds(f.ms ?? run.events.at(-1).ms));
  el("path").replaceChildren();
  run.steps.forEach((s,i) => {
    const call = s.calls[0], a = call?.action;
    const b = button(s.number+" · "+(a?.action || (call ? "Rejected" : "Read")), ()=>choose(i));
    if (a?.ok===false || call?.prediction.accepted===false) b.className="bad";
    el("path").append(b);
  });
  el("events").replaceChildren();
  el("source").hidden = true;
  run.events.forEach(e => {
    const tr = node("tr");
    const row = e.text ? JSON.parse(e.text) : {};
    const label = e.n!==undefined ? e.n+" rows" : e.event==="prediction" ? seconds(row.inference_ms)
      : e.event==="action" ? actionName(row)+" · "+(row.ok ? "success" : "failed")
      : e.event==="bound" ? (row.schema_ids?.length ?? 0)+" schema tokens" : row.status ?? "—";
    cells(tr,[seconds(e.ms),e.utc,e.step,e.event,label]);
    const td = node("td");
    td.append(button(e.src+" · "+e.line, () => {
      set("sourceTitle",e.src+" · line "+e.line);
      set("line",e.text ?? sources.get(e.line));
      el("source").hidden=false;
      el("source").scrollIntoView({block:"nearest"});
    }));
    tr.append(td);
    el("events").append(tr);
  });
  el("decision").hidden=el("readings").hidden=!run.steps.length;
  set("notice",run.notes.join(" "));
  if (run.steps.length) choose(0);
}
function choose(index) {
  selected=index;
  const step=run.steps[index], call=step.calls[0];
  const p=call?.prediction ?? {}, a=call?.action ?? {}, b=call?.schema ?? {};
  el("prev").disabled=index===0;
  el("next").disabled=index===run.steps.length-1;
  [...el("path").children].forEach((button,i) => button.setAttribute("aria-pressed",i===index));
  set("stepTitle","Step "+step.number);
  set("pose",pose(p));
  set("notice",[...run.notes,...step.warnings].join(" "));
  set("budget",call ? (p.input_ids?.length ?? "—")+" / 256 tokens" : "");
  set("prompt",p.request ?? "No request was recorded for this step.");
  set("output",p.raw ?? "—");
  set("speed",call ? (p.output_ids?.length ?? "—")+" tokens · "+seconds(p.inference_ms) : "");
  set("result",a.action ? a.ok ? "Succeeded" : "Failed" : p.accepted===false ? "Rejected" : "No action");
  el("result").className="chip"+(a.ok ? " ok" : "");
  set("command",actionName(a));
  const detail = [p.reason, a.detail, a.deferred ? "Only the first call was considered. Additional calls skipped · "+a.deferred : ""];
  set("detail",detail.filter(Boolean).join(" · "));
  set("post",a.action ? [pose(a),a.fuel+" fuel",a.inventory?.length ? a.inventory.map(i=>i.count+" × "+i.name).join(", ") : "Empty inventory"].join(" · ") : "");
  set("schemaTitle","Tool schema · "+(b.schema_ids?.length ?? 0)+" tokens, bound separately");
  set("schema",b.schema ?? "No schema in this step");
  set("tokens","Input decoded from IDs\n"+(call?.decoded ?? "Unavailable")+"\n\nInput IDs\n"+JSON.stringify(p.input_ids ?? [])+
    "\n\nGenerated IDs\n"+JSON.stringify(p.output_ids ?? [])+"\n\nSchema IDs\n"+JSON.stringify(b.schema_ids ?? []));
  sensorRows=[];
  const n={scan:0,sense:0}, used={scan:0,sense:0}, origins=[];
  step.sensors.forEach(r => {
    const {origin,rows,direction}=JSON.parse(r.text);
    origins.push(r.kind+" · line "+r.line+" · origin ("+origin.join(", ")+")"+(direction?" "+direction:""));
    Object.values(rows).forEach((v,i) => {
      const [shown,label]=r.labels[i];
      n[r.kind]++; used[r.kind]+=Number(shown);
      const offset=[v.x,v.y,v.z], world=offset.map((x,j)=>x+origin[j]);
      sensorRows.push({kind:r.kind,shown,fields:[r.kind,i+1,v.name,offset.join(", "),world.join(", "),
        v.item ? v.count+" × "+v.item : "—",shown?"Yes":"No",label]});
    });
  });
  set("counts","In request · "+used.scan+" of "+n.scan+" blocks · "+used.sense+" of "+n.sense+(n.sense===1?" entity":" entities"));
  set("selection",run.brief
    ? "The compact request includes only the nearest tree part, chest and entity by Manhattan distance. Lua leaves the other sensor rows out by design. The tool schema omits descriptions."
    : "Lua selects the nearest entity, tree part, chest and log, then checks the five nearest blocks and skips duplicates. It ranks by Manhattan distance and removes trailing rows only if the request reaches 256 tokens. The rest stay in the sensor log.");
  set("origins",origins.join("   /   "));
  set("raw",step.sensors.map(s=>s.text).join("\n"));
  el("kind").value=el("include").value=el("filter").value="";
  renderRows();
}
function renderRows() {
  const kind=el("kind").value, include=el("include").value, search=el("filter").value.toLowerCase();
  const body=el("rows");
  body.replaceChildren();
  sensorRows.forEach(({kind:k,shown,fields})=>{
    if ((kind && kind!==k) || (include && include!==(shown?"yes":"no")) || !fields.join(" ").toLowerCase().includes(search)) return;
    const tr=node("tr");
    cells(tr,fields);
    tr.children[2].className="name";
    if(shown)tr.className="shown";
    body.append(tr);
  });
  set("visible",body.children.length+" / "+sensorRows.length+" rows");
  el("sensorScroll").scrollTop=0;
}
function save(name) {
  const content=run.events.filter(e=>e.src===name).sort((a,b)=>a.line-b.line).map(e=>(e.text??sources.get(e.line))+"\n");
  const url=URL.createObjectURL(new Blob(content,{type:"application/x-ndjson"}));
  const link=node("a");
  link.href=url; link.download=name; link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
}
runs.forEach((r,i)=>{
  const title=r.brief?"Compact prompt":"Detailed prompt";
  const tab=button(title,()=>changeRun(i));
  const count=r.events.filter(e=>e.event==="action").length;
  tab.append(node("small",r.name+" · "+count+" action"+(count===1?"":"s")));
  el("run").append(tab);
});
el("next").onclick=()=>choose(selected+1);
el("prev").onclick=()=>choose(selected-1);
el("close").onclick=()=>el("source").hidden=true;
el("kind").onchange=el("include").onchange=el("filter").oninput=renderRows;
el("controller").onclick=()=>save("primitive.log");
el("sensorLog").onclick=()=>save("sensors.jsonl");
changeRun(0);
</script>
</body></html>'''

if __name__ == "__main__":
    main()
