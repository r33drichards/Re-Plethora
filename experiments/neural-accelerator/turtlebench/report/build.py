"""Regenerate the offline Minecraft fuel and beacon report with the Python standard library."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent


def read(path):
    return json.loads(path.read_text())


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def fuel_run(folder):
    summary = read(folder / "summary.json")
    events = lines(folder / "onboard.jsonl")
    frames = lines(folder / "sensors.jsonl")
    decisions = [r for r in events if r["event"] == "prediction"]
    results = {r["step"]: r for r in events if r["event"] == "result"}
    assert len(decisions) == summary["decisions"] == len(frames) // 2
    assert len(frames) == 2 * len(decisions)
    assert len(results) == summary["executed"]
    loaded, = [e for e in events if e["event"] == "loaded"]
    steps = []
    for i, pred in enumerate(decisions):
        scan, sense = frames[2*i:2*i+2]
        assert scan["type"] == "scan" and sense["type"] == "sense"
        assert pred["step"] == i + 1
        assert scan["origin"] == sense["origin"]
        assert [[r[k] for k in ("x", "y", "z", "name")] for r in scan["rows"]] == pred["obs"]["blocks"]
        assert loaded["actions"][pred["logits"].index(max(pred["logits"]))] == pred["action"]
        assert len(pred["features"]) == 146
        receipt = results.get(i+1)
        assert pred["action"] == (receipt["action"] if receipt else "stop")
        steps.append(dict(pred=pred, sensors=[scan, sense], result=receipt))
    name = folder.name
    title = "Stock sensor" if name == "baseline" else "Batched · Harbor" if name.startswith("harbor-") else "Batched sensor"
    comparison = folder / "comparison.json"
    return dict(id=name, label=title, summary=summary, goal=loaded["goal"], success=summary["passed"],
                checks=read(comparison) if comparison.exists() else summary["checks"],
                start=read(folder/"before.json"), finish=events[-1], final=summary["final"],
                setup=events[:3], loaded=loaded, steps=steps)


def beacon_runs():
    root = BENCH / "mc_harbor/results/fresh"
    if (root / "construction/submission.json").is_file():
        folder = root / "construction"
        submitted = read(folder / "submission.json")
        outcomes = read(folder / "outcomes.json")
        rewards = read(folder / "reward.json")
    else:
        root = BENCH.parent / "deps/mc-harbor-fresh"
        folder, = (root / "jobs/construction").glob("construction__*")
        submitted = read(folder / "agent/submission.json")
        outcomes = read(folder / "verifier/outcomes.json")
        rewards = read(folder / "verifier/reward.json")
    runs = []
    for profile, title in [("reference", "Scripted control"), ("v3", "TACT V3"), ("specialist", "Sensor specialist")]:
        run, = submitted[profile]
        verdict, = outcomes[profile]
        assert rewards[profile] == int(verdict["success"])
        session = run["session"]
        ledger = lines(root / f"ledger/{session}.jsonl")
        assert len(run["trace"]) + 1 == len(ledger)
        assert verdict["after"] == ledger[-1]["response"]["after"]
        assert all(r["response"]["session"] == session for r in ledger)
        steps = []
        for i, t in enumerate(run["trace"]):
            prev = ledger[i]["response"]
            sensor = prev["steps"][0] if i else prev["initial"]
            assert prev["after"]["pos"] == t["obs"]["pos"]
            steps.append(dict(pred=t, sensors=sensor, result=ledger[i+1]))
        runs.append(dict(id=profile, label=title, goal=run["trace"][0]["request"], steps=steps,
                         success=verdict["success"], final=verdict["after"], checks=verdict["errors"],
                         start=ledger[0], reward=rewards[profile],
                         summary={k: v for k, v in run.items() if k != "trace"}))
    return runs


def coverage(path):
    """A session appears in several archived tasks. Embed its actions just once."""
    if not path.is_file():
        return None
    source = read(path)
    summary = source["summary"]
    lookup, sessions, goals, actions = {}, [], {}, {}
    for row in source["rows"]:
        key = (row["archive"], row["session"])
        if key not in lookup:
            lookup[key] = len(sessions)
            record = {k: row[k] for k in ("family", "profile", "archive", "suite", "session", "success",
                                           "errors", "elapsed_ms", "calls", "canonical_id")}
            record.update(g=goals.setdefault(row["goal"], len(goals)),
                          a=actions.setdefault(tuple(row["actions"]), len(actions)), links=[])
            sessions.append(record)
        record = sessions[lookup[key]]
        assert row["success"] == record["success"]
        assert tuple(row["actions"]) in actions and actions[tuple(row["actions"])] == record["a"]
        record["links"].append([row["folder"], row["id"]])
    assert len(sessions) == summary["unique_sessions"]
    bench = [r for r in sessions if r["profile"] == "v3" and r["family"] != "beacon-build"]
    assert len(bench) == summary["legacy_sessions"]
    assert sum(r["success"] for r in bench) == summary["legacy_passed"]
    ticks = {}
    for archive in {r["archive"] for r in bench}:
        clock = path.parents[1] / archive / "tick_ms"
        if clock.is_file():
            ticks[archive] = int(clock.read_text().strip())
    print(f"Embedded {len(sessions)} unique sessions across {len(source['rows'])} task entries")
    return dict(summary=summary, sessions=sessions, goals=list(goals), actions=list(actions), ticks=ticks)


def main():
    if not __debug__:
        raise RuntimeError("Run without -O to validate the inputs")
    base = BENCH / "speed/results"
    order = ["baseline", "fast01", "harbor-3defd86dca6a"]
    fuel = [fuel_run(base/name) for name in order]
    assert all(r["success"] and r["checks"].get("passed", True) for r in fuel)
    beacon = beacon_runs()
    index = coverage(BENCH / "mc_harbor/results/coverage/coverage.json")
    report = json.dumps(dict(fuel=fuel, beacon=beacon, coverage=index), separators=(",", ":"), allow_nan=False)
    (HERE / "index.html").write_text(HTML.replace("{{RESULTS}}", report.replace("<", r"\u003c")))
    for run in fuel + beacon:
        print(run["id"], len(run["steps"]), "decisions", "pass" if run["success"] else "fail")


HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<title>TurtleBench · Minecraft field results</title>
<style>
:root{--ink:#183437;--muted:#506663;--green:#056554;--mint:#dcf2e8;--line:#d5e1db;--white:#fff;--rust:#9d401c;--mono:ui-monospace,Consolas,monospace}
*{box-sizing:border-box;min-width:0}
[hidden]{display:none!important}
body{font:15px/1.48 system-ui,sans-serif;color:var(--ink);background:#f1f4ef;margin:0;font-variant-numeric:tabular-nums}
header{background:var(--ink);color:#fff;border-bottom:4px solid #8addb3}
main,.head{width:min(1110px,94%);margin:auto}
.head,.line,.tabs,.flex{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.head,.line{justify-content:space-between}
.head{padding:15px 0}
.head b{font-size:18px;letter-spacing:-.5px}
.head b:before{content:"";display:inline-block;width:13px;height:13px;margin-right:10px;background:#95e3be;box-shadow:4px 4px #4d9a82}
.head span{font:12px var(--mono);color:#cceee1}
p,h1,h2,h3{margin:0}
h1,h2{font:normal clamp(31px,4vw,44px)/1.1 Georgia,serif;letter-spacing:-.03em}
h2{font-size:27px}
small,.small{font-size:13px;color:var(--muted)}
.eyebrow{font:600 12px var(--mono);text-transform:uppercase;letter-spacing:.08em;color:var(--green)}
section{margin:18px 0}
.card{background:white;border:1px solid var(--line);padding:20px;border-radius:14px}
button,select{font:600 14px system-ui;color:inherit;background:#fff;border:1px solid #cad7d1;padding:8px 13px;border-radius:8px;cursor:pointer}
button:hover:not(:disabled),select:hover{border-color:var(--green);background:#eef7f1}
button[aria-pressed="true"],button[aria-pressed="true"]:hover{background:var(--ink);border-color:var(--ink);color:white}
button:disabled{cursor:default;opacity:.45}
:focus-visible{outline:3px solid #cf6f2d;outline-offset:2px}
.tabs{gap:5px}
#intro{font-size:16px;margin-top:8px;max-width:92ch}
.tablewrap{overflow-x:auto;margin:15px 0 10px}
table{width:100%;border-collapse:collapse;text-align:right;white-space:nowrap}
th{font-size:12px;color:var(--muted);font-weight:550}
th,td{padding:7px 11px;border-bottom:1px solid var(--line)}
td{font:14px var(--mono)}
th:first-child,td:first-child{text-align:left;position:sticky;left:0;background:white}
td button{padding:7px 10px;font-size:13px}
.selected,.selected td:first-child{background:#f0faf4}
.bar{display:inline-block;height:7px;background:#327d68;border-radius:3px;margin-right:10px}
.good,.bad{font:600 13px var(--mono);padding:4px 7px;border-radius:5px;color:var(--green);background:var(--mint)}
.bad{background:#ffede3;color:var(--rust)}
#explain{max-width:100ch}
#trace{display:grid;grid-template-columns:1fr;gap:13px}
#goal{padding:12px 15px;border-left:3px solid #278469;background:#f1f6f1;border-radius:0 6px 6px 0;font-size:16px}
#grid{display:grid;grid-template-columns:repeat(22,1fr);gap:3px}
#grid.beacon{grid-template-columns:repeat(3,1fr);width:min(100%,285px);margin:auto}
.cell{position:relative;display:grid;place-items:center;height:44px;border-radius:5px;font:600 14px var(--mono);background:#e8eeea;border:1px solid #dbe4de}
.ore{background:#ecd0ab;color:#593b1d;border-color:#d9b689}
.rock{background:#3b4e51;color:white}
.chest{background:#fcdf7f;color:#725410;border-color:#e5bf4e}
.iron{background:#bdced8;border-color:#acbbc4}
.light{background:#a5e8fb;border-color:#5dbacf}
.turtle{background:var(--green);color:white;border-color:#075345;box-shadow:0 0 0 2px #96d0bb}
#legend{font-size:12px;margin-top:8px;text-align:center;color:var(--muted)}
#cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:6px}
#cards div{border-radius:8px;padding:9px 12px;background:#f1f4f1}
#cards b{display:block;font:600 15px var(--mono);margin-top:4px;overflow-wrap:anywhere}
#action{font:600 24px var(--mono);color:var(--green)}
#scrub{display:grid;grid-template-columns:auto 1fr auto;gap:12px}
input[type=range]{margin:0;width:100%;cursor:pointer;accent-color:var(--green)}
#steps{display:flex;gap:5px;flex-wrap:wrap;max-height:144px;overflow:auto}
#steps button{font:13px var(--mono);padding:6px 8px;min-height:32px}
#steps button span{font-size:11px;opacity:.8;margin-right:6px}
#jump{width:min(280px,100%);padding-left:10px}
#inspect{margin-top:5px;padding-top:15px;border-top:1px solid var(--line)}
#catalog h1{margin-bottom:9px}
#totals{margin:14px 0 8px}
#totals b{font:600 22px var(--mono);color:var(--green)}
#totals span{padding:11px 14px;background:#edf6f0;border-radius:8px;display:grid;flex:1;min-width:120px}
#catalog label{font-size:13px;color:var(--muted)}
#catalog select{display:block;width:100%;margin-top:3px;color:var(--ink)}
#filters{display:grid;grid-template-columns:1.4fr 1fr 1fr;gap:10px;margin:15px 0}
#families{display:grid;grid-template-columns:repeat(auto-fit,minmax(136px,1fr));gap:6px;margin:12px 0}
#families button{text-align:left;display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px;font-size:13px;padding:9px}
#families span{font:12px var(--mono)}
#families i{display:block;width:100%;height:5px;background:linear-gradient(90deg,#56ac8a var(--p),#df9668 var(--p));border-radius:4px}
#caseInfo{margin-top:17px;border-top:1px solid var(--line);padding-top:16px}
#caseInfo p{margin:10px 0;overflow-wrap:anywhere}
#caseInfo h2{overflow-wrap:anywhere}
#caseSteps{display:flex;gap:6px;flex-wrap:wrap}
#caseSteps span{font:13px var(--mono);background:#ecf3ef;padding:6px 9px;border-radius:5px}
#caseSteps small{margin-right:5px;font-size:11px}
#caseSteps span.flag{background:#ffede3;color:var(--rust)}
#caseErrors{color:var(--rust)}
#pane{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,360px),1fr));gap:12px}
#pane>div{display:flex;flex-direction:column;gap:5px}
pre{margin:0;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;background:#163338;color:#eefcf3;max-height:420px;flex:1;font:13px/1.55 var(--mono);padding:12px;border-radius:9px}
footer{margin:16px 0 30px;color:var(--muted);font-size:13px}
details{border-top:1px solid var(--line);padding-top:10px}
summary{cursor:pointer;font-weight:600}
details pre{margin-top:9px}
@media(max-width:680px){
 .card{padding:13px}
 .head span{font-size:11px}
 #grid{gap:2px}
 .cell{font-size:10px;height:34px;border-radius:3px}
 #grid.beacon .cell{font-size:14px}
 button,select{font-size:13px;padding:7px 9px}
 #cards{grid-template-columns:repeat(2,1fr)}
 #filters{grid-template-columns:1fr 1fr}
 #filters label:first-child{grid-column:1/-1}
 #runs,#runs tbody{display:block}
 #runs thead{display:none}
 #runs tr{display:grid;grid-template-columns:repeat(5,1fr);align-items:center;padding:6px 0;border-bottom:1px solid var(--line)}
 #runs td{font-size:12px;border:none;text-align:center;padding:4px 0}
 #runs td:first-child{position:static;grid-column:1/5;text-align:left}
 #runs td:last-child{grid-row:1;grid-column:5}
 #runs td[data-short]::before{content:attr(data-short);display:block;font:11px system-ui;margin-bottom:2px;color:var(--muted)}
 #runs td:nth-child(2){font-weight:bold}
 th,td{padding:6px}
 td button{font-size:12px}
 #jump{width:100%}
 .bar{display:none}
}
@media(max-width:370px){#runs td{font-size:11px}#runs td[data-short]::before{font-size:10px}}
</style>
</head>
<body>
<header><div class="head"><b>TurtleBench</b><span>Minecraft 1.21.1 · CC:Tweaked 1.123.0</span></div></header>
<main>
<section class="line">
 <div class="tabs"><button id="fuel">Fuel return</button><button id="beacon">Beacon build</button><button id="coverage" hidden>Coverage</button></div>
 <p class="eyebrow" id="mode"></p>
</section>
<section class="card" id="score">
 <h1 id="title"></h1>
 <p id="intro"></p>
 <div class="tablewrap"><table id="runs" aria-label="Individual runs in seconds"></table></div>
 <p class="small" id="explain"></p>
</section>
<section class="card" id="catalog" hidden>
 <h1>Which tasks did V3 finish?</h1>
 <p id="totalText"></p>
 <div class="flex" id="totals"></div>
 <p class="small" id="mapping"></p>
 <div id="filters">
  <label>Task folder<select id="folder"></select></label>
  <label>Family<select id="family"></select></label>
  <label>Result<select id="outcome"><option value="any">All results</option><option value="fail">Failures only</option><option value="pass">Passes only</option></select></label>
 </div>
 <div class="line"><h2>Passes by family</h2><small>Choose a family to inspect its runs.</small></div>
 <div id="families"></div>
 <label><span id="matchText">Case</span><select id="case"></select></label>
 <article id="caseInfo">
  <div class="line"><div class="flex"><h2 id="caseName"></h2><span id="caseStatus"></span></div><button id="saveCase">Save case JSON ↓</button></div>
  <p id="caseMeta" class="small"></p>
  <p id="caseGoal"></p>
  <p id="caseErrors"></p>
  <h3>Decisions in order</h3>
  <p id="caseTiming" class="small"></p>
  <div id="caseSteps"></div>
  <p id="locations" class="small"></p>
 </article>
</section>
<section class="card" id="trace">
 <div class="line"><div><p class="eyebrow" id="runID"></p><h2>Decision replay</h2></div><button id="save">Save run JSON ↓</button></div>
 <p id="goal"></p>
 <p class="small" id="inputs"></p>
 <div class="line"><div class="flex" aria-live="polite"><b id="number" class="eyebrow"></b><strong id="action"></strong><span id="result"></span></div><select id="jump" aria-label="Jump to event"></select></div>
 <div><div id="grid"></div><p id="legend"></p></div>
 <div id="cards"></div>
 <div id="scrub"><button id="prev" aria-label="Previous step">←</button><input id="slider" type="range" min="1" step="1" aria-label="Decision"><button id="next" aria-label="Next step">→</button></div>
 <div id="steps"></div>
 <div class="line" id="inspect"><h2>Raw records</h2><button id="saveStep">Save decision JSON ↓</button></div>
 <div class="tabs" id="tabs"></div>
 <p class="small" id="hint"></p>
 <div id="pane"></div>
 <details><summary>Run checks and timing</summary><pre id="checks"></pre></details>
</section>
<footer>Offline report · Click a run name to switch trials. Times are wall-clock measurements from individual runs. All panels and downloads use embedded JSON.</footer>
</main>
<script type="application/json" id="source">{{RESULTS}}</script>
<script>
'use strict';
const $=id=>document.getElementById(id), data=JSON.parse($('source').textContent);
const txt=(id,v)=>$(id).textContent=v;
const el=(tag,text,css)=>{const n=document.createElement(tag); if(text!==undefined)n.textContent=text; if(css)n.className=css;return n};
const button=(s,fn)=>{const n=el('button',s);n.onclick=fn;return n};
const mark=(n,v)=>n.setAttribute('aria-pressed',String(v));
const sec=ms=>(ms/1000).toFixed(3)+' s', csv=t=>Array.isArray(t)?t.join(', '):t;
const steel=obs=>obs.items.filter(r=>r[1].endsWith('raw_iron')).reduce((n,t)=>n+t[2],0);
const pp=x=>JSON.stringify(x,null,2).replace(/\[\s+([^\[\]{}]+?)\s+\]/g,(_,v)=>'['+v.replace(/,\s+/g,', ')+']');
const item=t=>t.split(':').pop();
let fuel,run,cursor,panel;
function choose(isFuel,index) {
  $('catalog').hidden=true;
  $('score').hidden=$('trace').hidden=false;
  mark($('coverage'),false);
  const keep=isFuel===fuel;
  fuel=isFuel;
  const group=fuel?data.fuel:data.beacon;
  run=group[index];
  mark($('fuel'),fuel);mark($('beacon'),!fuel);
  txt('mode',fuel?'Live · onboard V3':'Live · host control');
  txt('title',fuel?'Back for coal, then through the seam':'Did the beacon light up?');
  const [base,fast,harbor]=data.fuel.map(r=>r.summary.timing.total_through_stop_ms);
  const saved=100*(base-fast)/base;
  txt('intro',fuel?'The batched sensor cut the time from '+sec(base)+' to '+sec(fast)+' in one paired trial ('+saved.toFixed(1)+'% less). A separate Harbor repeat took '+sec(harbor)+'. All three runs ended with 12 raw iron and 61 fuel.':
    'The scripted control and a separately trained specialist activated the beacon. TACT V3 chose stop at the first decision. Each profile started with nine iron blocks and a beacon on a fresh turtle.');
  txt('explain',fuel?'Total runs from Lua startup through stop. Active time excludes loading and goal encoding. Batching combines block, entity and floor reads. Earlier reads can shift animation waits into the next command. Both batched runs matched the baseline’s sensor rows, features, logits, decisions and final state. Server load varied.':
    'The host sent one primitive per decision. No command was sent for stop. After the loop the server waited 160 ticks. Both successful builds had level 1, one beam segment and visible sky. Each profile ran once, under different server loads.');
  const t=$('runs'); t.replaceChildren();
  const header=t.createTHead().insertRow();
  const labels=fuel?['Run','Total','Active','Sensing','Prediction','Direct calls','Grade']:['Controller','Loop + wait','Setup','Decision loop','Wait','Calls','Grade'];
  for(const s of labels)header.append(el('th',s));
  const elapsed=r=>fuel?r.summary.timing.total_through_stop_ms:r.summary.elapsed_ms+r.summary.settling_ms;
  const max=Math.max(...group.map(elapsed)), body=t.createTBody();
  for(const [i,r] of group.entries()){
    const row=body.insertRow(), select=button(r.label,()=>choose(fuel,i));
    mark(select,r===run);row.classList.toggle('selected',r===run);
    row.insertCell().append(select);
    const duration=row.insertCell(),bar=el('i',undefined,'bar');
    bar.style.width=70*elapsed(r)/max+'px';duration.append(bar,sec(elapsed(r)));
    const m=r.summary,t=m.timing;
    const metrics=fuel?[t.active_through_stop_ms,t.sensing_ms,t.prediction_ms,t.direct_command_ms].map(sec):
      [sec(m.setup_ms),sec(m.elapsed_ms),sec(m.settling_ms),r.steps.length-1];
    for(const value of metrics)row.insertCell().textContent=value;
    row.insertCell().append(el('span',r.success?'Pass':'Fail',r.success?'good':'bad'));
    const short=fuel?['Total','Active','Sense','Predict','Calls']:['Total','Setup','Loop','Wait','Calls'];
    short.forEach((s,j)=>row.children[j+1].setAttribute('data-short',s));
  }
  txt('runID',run.label+' · '+(fuel?run.id:'session '+run.summary.session));
  txt('goal',run.goal);
  txt('inputs',fuel?'The turtle started with 11 fuel for 12 ore blocks. It backed up nine blocks and reached the chest with one fuel left. TACT encoded the '+run.loaded.input_ids.length+'-token goal once on the neural accelerator. Each decision used the cached goal and 146 sensor features. Readings below precede the selected action.':
      run.id==='specialist'?'This fixed-task network used sensors and relative position. It ignored the text. All 31 local feature vectors also occurred in training on rotated, partially built platforms.':
      run.id==='reference'?'The scripted route used no model. The observations show what the turtle saw before each call.':
      'The calibrated TACT policy received this instruction and features from the initial observation. Its stop decision left all materials in the inventory.');
  txt('checks',pp({summary:run.summary,checks:run.checks,reward:run.reward}));
  $('slider').max=run.steps.length;$('slider').disabled=run.steps.length===1;
  $('steps').replaceChildren(...run.steps.map(({pred},i)=>{
    let b=button(pred.action,()=>seek(i));b.prepend(el('span',i+1));return b;
  }));
  const jumps=new Map([[0,'Start']]);
  run.steps.forEach(({pred},i)=>{
    const notes=fuel?{suckDown:'Take coal',refuel:'Refuel'}:{select2:'Select beacon'};
    if(notes[pred.action])jumps.set(i,notes[pred.action]);
    if(pred.action==='back'&&pred.obs.previous!=='back')jumps.set(i,'Turn back');
    if(pred.obs.previous==='refuel')jumps.set(i,'After refueling');
    if(pred.action==='dig'&&pred.obs.previous==='forward'&&steel(pred.obs)===1)jumps.set(i,'Resume mining');
    if(pred.action==='placeDown'&&pred.obs.slot===2)jumps.set(i,'Place beacon');
  });
  jumps.set(run.steps.length-1,'Stop');
  $('jump').replaceChildren(new Option('Jump to an event…',''),...[...jumps].map(([i,label])=>new Option((i+1)+' · '+label,i)));
  panel=keep?panel:0;
  const tabs=fuel?['Observation','Sensor rows','Tokens & features','Action scores','Result','Final world']:['Observation','CC readings','Decision','Server receipt','Final world'];
  $('tabs').replaceChildren(...tabs.map((label,i)=>button(label,()=>{panel=i;raw()})));
  seek(keep&&fuel?cursor:0);
}
function map(obs){
  const grid=$('grid');grid.className=fuel?'':'beacon';grid.replaceChildren();
  const [x,y,z]=obs.pos;
  const blocks=new Map(obs.blocks.map(([a,b,c,name])=>[[x+a,y+b,z+c].join(),item(name)]));
  function cell(a,c) {
    const tile=blocks.get([a,0,c].join()),under=blocks.get([a,-1,c].join()),above=blocks.get([a,1,c].join());
    let [label,css]=tile==='bedrock'?['B','rock']:tile==='iron_ore'?['◆','ore']:
      under==='chest'?['C','chest']:above==='beacon'?['Beacon','light']:
      tile==='iron_block'?['Iron','iron']:['·',''];
    if(x===a&&z===c){label=fuel?'T':({north:'↑',south:'↓',east:'→',west:'←'})[obs.facing]+' Turtle';css='turtle'}
    const node=el('div',label,'cell '+css);
    node.title='X '+a+', Z '+c+' · '+(above||tile||under||'clear')+(css==='turtle'?' · turtle':'');
    grid.append(node);
  }
  if(fuel)for(let c=-13;c<=8;c++)cell(0,c);
  else for(let c=-2;c<=0;c++)for(let a=0;a<=2;a++)cell(a,c);
  txt('legend',fuel?'North ←   B bedrock   ·   ◆ ore   ·   T turtle   ·   C chest below   → South':
    'Overhead view before the action · North is up · The turtle icon covers its tile');
}
function seek(i){
  cursor=Math.max(0,Math.min(run.steps.length-1,i));
  $('slider').value=cursor+1;
  $('prev').disabled=!cursor;$('next').disabled=cursor===run.steps.length-1;
  $('jump').value=[...$('jump').options].some(o=>o.value===String(cursor))?String(cursor):'';
  const sel=run.steps[cursor], t=sel.pred, obs=t.obs;
  const ok=fuel?sel.result?.ok:t.ok;
  txt('number','Step '+(cursor+1)+' / '+run.steps.length);
  txt('action',t.action);
  const stop=t.action==='stop';
  txt('result',stop?(run.success?'Passed':'Failed'):(ok?'OK':'Failed'));
  $('result').className=(stop?run.success:ok)?'good':'bad';
  const list=$('steps');
  [...list.children].forEach((b,j)=>mark(b,j===cursor));
  const b=list.children[cursor],dy=b.getBoundingClientRect().top-list.getBoundingClientRect().top;
  if(dy<0||dy+b.offsetHeight>list.clientHeight)list.scrollTop+=dy-35;
  map(obs);
  const stats=[['Position XYZ',csv(obs.pos)],['Fuel',obs.fuel],['Slot',obs.slot]];
  if(fuel){
    const distance=Math.abs(obs.fuel_chest[0])+Math.abs(obs.fuel_chest[2]);
    stats.push(['Chest distance',distance],['Fuel margin',obs.fuel-distance],['Raw iron',steel(obs)],['Coal',obs.items.find(r=>item(r[1])==='coal')?.[2]||0]);
  } else {
    stats.push(['Iron blocks',obs.items.find(r=>item(r[1])==='iron_block')?.[2]||0],['Facing',obs.facing]);
  }
  stats.push(['Elapsed',sec(t.ms??t.elapsed_ms)]);
  $('cards').replaceChildren(...stats.map(([k,v])=>{const box=el('div');box.append(el('small',k),el('b',v));return box}));
  raw();
}
function raw(){
  [...$('tabs').children].forEach((b,i)=>mark(b,panel===i));
  const pane=$('pane'),s=run.steps[cursor],t=s.pred,obs=t.obs;
  const title=$('tabs').children[panel].textContent;
  pane.replaceChildren();
  function show(heading,value){
    const col=el('div');
    col.append(el('b',heading),el('pre',pp(value)));
    pane.append(col);
  }
  let note='';
  if(title==='Observation'){
    note='Position is relative to the starting turtle. Block and entity coordinates are offsets from the current turtle. East, up and south are positive X, Y and Z.';
    if(fuel)note+=' Fuel margin is current fuel minus horizontal distance to the chest.';
    show('Before action',obs);
    const {obs:_,features,logits,...decision}=t;
    show(fuel?'Prediction and timings':'Logged decision',decision);
  }else if(title==='Sensor rows'){
    note='Raw scan and sense records in server order. Only loose item entities are included in the policy observation. An empty rows array means no entities were reported.';
    show('Block scan',s.sensors[0]);show('Entity scan',s.sensors[1]);
  }else if(title==='Tokens & features'){
    note='The goal was encoded once. The 512-value embedding was retained in memory and was not written to this log. The binary features are logged for each decision.';
    show('Loaded instruction',run.loaded);show('Sensor features',t.features);
  }else if(title==='Action scores'){
    note='Scores are raw logits, sorted highest first. The second panel keeps the original action and logit order. The largest score determines the action.';
    const order=run.loaded.actions.map((action,i)=>({action,logit:t.logits[i]}));
    show('All actions',order.sort((a,b)=>b.logit-a.logit));show('Original values',{action:t.action,confidence:t.confidence,actions:run.loaded.actions,logits:t.logits});
  }else if(title==='Result'){
    note=t.action==='stop'?'Stop ends the controller without issuing a turtle call.':'The receipt includes inventory, fuel and position after this action. The observation on the right was taken before the call.';
    show('After action',s.result||run.finish);show('Before action',obs);
  }else if(title==='CC readings'){
    note='The turtle sampled these readings before the decision. GameTest position, heading and terrain complete the host observation.';
    show('CC sensor record',s.sensors);
  }else if(title==='Decision'){
    note='This record contains the fields saved by the host. The scripted control has no model scores.';
    show('Full decision',t);
  }else if(title==='Server receipt'){
    note=t.action==='stop'?'The finish request waited 160 ticks without issuing another turtle call.':'The Java observer saved the command and independent before and after states.';
    show('Request',s.result.request);show('Response',s.result.response);
  }else{
    const beacon=run.final.blocks.find(b=>item(b.name)==='beacon');
    note=fuel?'Final state after stop, recorded independently by the Minecraft observer.':
      beacon?'The server recorded level '+beacon.beacon_levels+', '+beacon.beam_segments+' beam segment and visible sky.':'No beacon was placed. The verifier reported '+run.checks.join(', ')+'.';
    show('Final Minecraft state',run.final);
    show('Initial Minecraft state',fuel?run.start:run.start.response.after);
  }
  txt('hint',note);
}
function save(value,name){
  const a=el('a');
  a.download=name+'.json';
  a.href=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'}));
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000);
}
function initCoverage({summary:s,sessions,goals,actions,ticks}){
  $('coverage').hidden=false;
  $('coverage').onclick=()=>{
    $('score').hidden=$('trace').hidden=true;
    $('catalog').hidden=false;
    mark($('fuel'),false);mark($('beacon'),false);mark($('coverage'),true);
    txt('mode','Live · Harbor coverage');
  };
  const benchmark=sessions.filter(r=>r.profile==='v3'&&r.family!=='beacon-build');
  const folders=[...new Set(benchmark.flatMap(r=>r.links.map(v=>v[0])))].sort();
  txt('totalText','The calibrated V3 policy controlled real Minecraft turtles from the host. Each session counts once, even when multiple task folders use its result.');
  for(const [k,v] of [['Passed',s.legacy_passed],['Failed',s.legacy_sessions-s.legacy_passed],['Unique sessions',s.legacy_sessions],['Pass rate',(100*s.legacy_passed/s.legacy_sessions).toFixed(1)+'%']]){
    const box=el('span');box.append(el('b',v),el('small',k));$('totals').append(box);
  }
  const fast=benchmark.filter(r=>ticks[r.archive]&&ticks[r.archive]<50).length;
  txt('mapping',s.legacy_occurrences+' task entries across '+folders.length+' folders map to these sessions. Beacon construction and the onboard fuel test are separate. The beacon navigation family uses a gold marker.'+
    (fast?' '+fast+' sessions used faster game ticks for coverage. Server timing is not directly comparable.':''));
  const folder=$('folder'), family=$('family'), outcome=$('outcome'), selection=$('case');
  folder.replaceChildren(new Option('All benchmark folders',''),...folders.map(f=>new Option(f,f)));
  let active=[],pool=[];
  function describe(){
    const r=active[selection.selectedIndex];
    $('caseInfo').hidden=!r;
    if(!r)return;
    const sequence=actions[r.a], goal=goals[r.g], errors=Array.isArray(r.errors)?r.errors.join(' · '):r.errors;
    txt('caseName',r.canonical_id);
    txt('caseStatus',r.success?'Pass':'Fail');
    $('caseStatus').className=r.success?'good':'bad';
    txt('caseMeta',[r.family,r.archive+' / '+r.suite,'Session '+r.session].join(' · '));
    txt('caseGoal',goal);
    txt('caseErrors',r.success?'':errors||'The verifier did not award a pass.');
    const clock=ticks[r.archive]?' · '+ticks[r.archive]+' ms tick setting':'';
    txt('caseTiming',sequence.length+' decisions · '+r.calls+' turtle calls · '+sec(r.elapsed_ms)+' in the decision loop'+clock);
    const failed=new Set([...String(errors).matchAll(/(?:unauthorized edit|failed command) at (\d+)/g)].map(m=>+m[1]));
    $('caseSteps').replaceChildren(...sequence.map((a,i)=>{const node=el('span',a,failed.has(i+1)?'flag':'');node.prepend(el('small',i+1));return node}));
    txt('locations','Task entries · '+r.links.map(([f,id])=>f+' / '+id).join(' · '));
    const {g,a,...meta}=r;
    $('saveCase').onclick=()=>save({...meta,actions:sequence,goal},r.canonical_id);
  }
  function filter(){
    active=pool.filter(r=>(!family.value||r.family===family.value)&&
      (outcome.value==='any'||r.success===(outcome.value==='pass')));
    active.sort((a,b)=>Number(a.success)-Number(b.success)||a.canonical_id.localeCompare(b.canonical_id));
    selection.replaceChildren(...active.map((r,i)=>{
      const link=r.links.find(([f])=>f===folder.value);
      return new Option((r.success?'Pass':'Fail')+' · '+(link?link[1]:r.canonical_id)+' · '+r.family,i);
    }));
    selection.disabled=!active.length;
    txt('matchText',active.length?'Case · '+active.length+' matching sessions':'No matching sessions. Change a filter to inspect other cases.');
    for(const b of $('families').children)mark(b,b.dataset.family===family.value);
    describe();
  }
  function selectFolder(){
    pool=benchmark.filter(r=>!folder.value||r.links.some(v=>v[0]===folder.value));
    const groups=[...new Set(pool.map(r=>r.family))].sort();
    family.replaceChildren(new Option('All families',''),...groups.map(f=>new Option(f,f)));
    $('families').replaceChildren(...groups.map(f=>{
      const group=pool.filter(r=>r.family===f),n=group.filter(r=>r.success).length;
      const b=button(f,()=>{family.value=family.value===f?'':f;outcome.value='any';filter()});
      b.dataset.family=f;
      const bar=el('i');bar.style.setProperty('--p',100*n/group.length+'%');
      b.append(el('span',n+'/'+group.length),bar);
      return b;
    }));
    filter();
  }
  folder.onchange=selectFolder;
  family.onchange=outcome.onchange=filter;
  selection.onchange=describe;
  selectFolder();
}
if(data.coverage)initCoverage(data.coverage);
$('fuel').onclick=()=>choose(true,2);
$('beacon').onclick=()=>choose(false,2);
$('prev').onclick=()=>seek(cursor-1);
$('next').onclick=()=>seek(cursor+1);
$('slider').oninput=e=>seek(+e.target.value-1);
$('jump').onchange=e=>{if(e.target.value!=='')seek(+e.target.value)};
$('save').onclick=()=>save(run,run.id);
$('saveStep').onclick=()=>save({run:run.id,step:cursor+1,goal:run.goal,loaded:run.loaded,...run.steps[cursor]},run.id+'-step-'+(cursor+1));
choose(true,1);
</script>
</body>
</html>
"""


if __name__ == "__main__":
    main()
