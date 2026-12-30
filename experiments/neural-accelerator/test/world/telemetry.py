#!/usr/bin/env python3
"""Generate a standalone, offline log viewer from a real harvest run."""
import argparse
import csv
import json
from pathlib import Path

TARGETS = {
    "mangrove_log", "mangrove_roots", "muddy_mangrove_roots", "mangrove_leaves",
    "mangrove_propagule", "moss_carpet", "vine",
}


def data(directory):
    with (directory / "harvest-before.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    docks = [(int(r["x"]), int(r["y"]), int(r["z"])) for r in rows
             if r["block"].startswith("computercraft:turtle_")]
    if len(docks) != 1:
        raise ValueError("Expected one starting turtle in harvest-before.csv")
    x, y, z = docks[0]
    blocks = [[int(r["x"]) - x, int(r["y"]) - y, int(r["z"]) - z, r["block"]]
              for r in rows if r["block"].removeprefix("minecraft:") in TARGETS]
    if not blocks:
        raise ValueError("No starting mangrove coordinates")
    events = [json.loads(line) for line in (directory / "harvest.log").read_text().splitlines()
              if line.strip()]
    if not events or events[0]["event"] != "start":
        raise ValueError("Expected one harvest.log starting with the start event")
    if any(b["ms"] < a["ms"] for a, b in zip(events, events[1:])):
        raise ValueError("Time went backwards in harvest.log")
    return dict(dock=docks[0], blocks=blocks, events=events)


HTML = r'''<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<title>Mangrove harvest · Turtle telemetry</title>
<style>
*{box-sizing:border-box}
:root{--ink:#172c35;--slate:#50636a;--line:#d9dfdb;--teal:#126658;--coral:#c63f19}
body{background:#f4f5f0;color:var(--ink);font:15px/1.45 system-ui,sans-serif;margin:0}
main{max-width:1160px;margin:auto;padding:32px 26px 40px}
h1,h2,p,pre{margin:0}
h1{font:500 clamp(32px,4.8vw,54px)/1.13 Georgia,serif;letter-spacing:-.035em}
h2{font-size:17px;letter-spacing:-.02em}
.kicker,dt,.muted,small{color:var(--slate)}
.kicker{font-weight:700;font-size:11px;text-transform:uppercase;letter-spacing:.14em}
.mono,time,strong,dd,td{font-variant-numeric:tabular-nums}
.mono,time,pre{font-family:ui-monospace,monospace}
header,.row,.legend,nav,.controls,.stat{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header,.row{justify-content:space-between}
header{margin-bottom:24px}
#result{padding:5px 11px;border-radius:5px;background:#fae5de;color:#923113;font-weight:650;font-size:13px}
#result.ok{background:#dbede6;color:#155e48}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:0 0 22px}
.stats>div{border-top:1px solid #a8b8b1;padding:12px 0 0}
dd{margin:0;font-size:clamp(21px,3vw,30px);letter-spacing:-.03em;font-weight:600}
dt,small{font-size:13px}
.panel{background:white;border:1px solid var(--line);border-radius:15px;overflow:hidden}
.controls{padding:17px 20px 13px;border-bottom:1px solid var(--line)}
#elapsed{font-size:18px;font-weight:650}
#phase{font-size:15px;color:var(--teal);font-weight:700}
#activity{margin-left:auto;color:var(--slate);font-size:14px}
.scrub{display:flex;align-items:center;width:100%;gap:8px}
input{flex:1;min-width:64px;cursor:pointer;accent-color:var(--teal);margin:0;height:30px}
button{color:inherit;background:white;border:1px solid #d4dfda;padding:6px 11px;border-radius:6px;font:600 13px system-ui;cursor:pointer}
button:hover,button[aria-current=true]{background:#e5f2ee;color:var(--teal);border-color:#a2cbbf}
button[disabled]{opacity:.4;cursor:default}
button:focus-visible,input:focus-visible{outline:3px solid #f2bd58}
nav{gap:6px}
nav button{padding:5px 9px}
.context{display:grid;grid-template-columns:1fr 1fr;border-bottom:1px solid var(--line)}
.context article{padding:16px 20px;min-width:0;background:#f2f8f5}
.context article+article{border-left:1px solid var(--line);background:#f4f7fa}
.context .kicker{color:var(--teal)}
.context p{margin:7px 0;font-size:14px}
.context small{display:block}
#prompt{font:17px/1.4 Georgia,serif;overflow-wrap:anywhere}
#plan{font-size:14px;color:var(--teal);font-weight:650;overflow-wrap:anywhere}
.facts{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin:7px 0}
.facts dd{font-size:21px}
.facts small{font:12px/1.4 ui-monospace,monospace}
#control{margin:0 0 12px;padding:8px 12px;font-size:14px;border-left:3px solid #754eb8;background:#f0edf7}
.trace p{margin:12px 0 4px}
.trace pre{margin-top:4px}
.split{display:grid;grid-template-columns:minmax(0,1.9fr) minmax(320px,1fr)}
figure{margin:0;padding:18px 20px;background:linear-gradient(160deg,#fff,#f6faf8)}
#chart{width:100%;height:clamp(330px,40vw,467px);display:block}
.legend{gap:5px 14px;font-size:13px;color:var(--slate)}
.legend span{display:flex;align-items:center;gap:6px}
.dot{display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--color)}
.hollow{border:1.8px solid #71847d;background:none}
.dock{background:#172c35;border-radius:2px}
.route{width:14px;height:3px;border-radius:2px;background:var(--coral)}
aside{border-left:1px solid var(--line);padding:18px 20px;display:flex;flex-direction:column;gap:18px}
section+section{border-top:1px solid var(--line);padding-top:15px}
table{border-collapse:collapse;width:100%;margin:6px 0 0;font-size:14px}
td,th{padding:3px 0;text-align:right;font-weight:500;vertical-align:top}
th{text-align:left;color:var(--slate);font-weight:400}
td{font-weight:650}
.data{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:10px 0 6px}
.data dd{font-size:22px}
summary{font-weight:650;cursor:pointer}
details{margin-top:14px;padding:15px 20px}
details p{color:var(--slate);margin:6px 0;font-size:14px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;background:#f5f7f6;padding:12px;margin:8px 0;border-radius:6px}
footer{font-size:13px;color:var(--slate);margin-top:18px}
@media(max-width:820px){
 main{padding:22px 14px}.split{grid-template-columns:1fr}aside{border-left:none;border-top:1px solid var(--line)}
 .stats{grid-template-columns:repeat(2,1fr)}.controls,figure,aside,details{padding:14px}
 .context{grid-template-columns:1fr}.context article{padding:14px}
 .context article+article{border-left:0;border-top:1px solid var(--line)}
 #activity{width:100%;margin-left:0}.scrub{gap:4px}#elapsed{font-size:16px}
}
</style></head>
<body><main>
<header><div><p class="kicker">ComputerCraft &nbsp; / &nbsp; Turtle telemetry</p><h1>Mangrove harvest</h1></div><span id="result"></span></header>
<p id="control" hidden></p>
<dl class="stats">
 <div><dt>Start to chest delivery</dt><dd id="delivery"></dd></div>
 <div><dt>Setup &amp; inference</dt><dd id="setup"></dd></div>
 <div><dt>Mining through deposit</dt><dd id="work"></dd></div>
 <div><dt>Items delivered</dt><dd id="delivered"></dd></div>
</dl>
<div class="panel">
 <div class="controls">
  <time id="elapsed"></time><span id="phase"></span><span id="activity"></span>
  <div class="scrub">
   <button id="back" aria-label="Previous logged event" title="Previous logged event">←</button>
   <input type="range" id="seek" aria-label="Elapsed time in milliseconds" min="0" step="1" value="0">
   <button id="next" aria-label="Next logged event" title="Next logged event">→</button>
   <time id="end"></time>
  </div>
  <nav id="jumps" aria-label="Jump to event"></nav>
 </div>
 <div class="context">
  <article>
   <div class="row"><h2>What TACT received</h2><span class="kicker" id="modelCalls"></span></div>
   <p id="prompt"></p>
   <p class="mono" id="plan"></p>
   <small id="modelStatus"></small>
   <small id="modelNote"></small>
  </article>
  <article>
   <div class="row"><h2>What Lua tracks</h2><span class="kicker">Latest readings</span></div>
   <dl class="facts">
    <div><dt>Tree blocks</dt><dd id="seenBlocks"></dd><small id="blockAt"></small></div>
    <div><dt>Loose items</dt><dd id="seenLoose"></dd><small id="looseAt"></small></div>
    <div><dt>Inventory</dt><dd id="seenBag"></dd><small id="bagAt"></small></div>
   </dl>
   <p class="mono" id="location"></p>
   <small>Lua uses block and item coordinates to choose the route, inspect targets and collect drops. Each number shows its own observation time.</small>
  </article>
 </div>
 <div class="split">
  <figure>
   <div class="row"><h2>Block survey</h2><small id="coords" class="mono"></small></div>
   <canvas id="chart" role="img" aria-label="Starting block locations and recorded turtle trail"></canvas>
   <figcaption class="legend" id="key"></figcaption>
  </figure>
  <aside>
   <section>
    <h2>Turtle actions</h2>
    <dl class="data"><div><dt>Digs</dt><dd id="digs"></dd></div><div><dt>Moves</dt><dd id="moves"></dd></div><div><dt>Turns</dt><dd id="turns"></dd></div></dl>
    <small id="pose"></small>
   </section>
   <section>
    <h2>Sensor readings</h2>
    <table><tbody id="readings"></tbody></table>
    <small id="ambiguity"></small>
   </section>
   <section>
    <div class="row"><h2 id="cargoTitle">Turtle inventory</h2><small id="cargoTime"></small></div>
    <table><tbody id="cargo"></tbody></table>
    <small id="cargoNote"></small>
   </section>
  </aside>
 </div>
</div>
<details class="panel trace" open><summary>Exact TACT context and output</summary><div id="predictions"></div></details>
<details class="panel"><summary>How to read the survey</summary>
 <p id="origin"></p>
 <p>The plot starts with the server’s block coordinates. An orange trail connects logged moves. A dig removes the exact target. Other blocks can disappear between scans, including unsupported vines or decaying leaves.</p>
 <p>Scans give totals by type. A hollow circle marks each possible remaining position of a type if some disappeared without a recorded dig. All marks for that type clear when the scan reaches zero. The count of other losses is the initial total minus logged digs and the latest remaining count, adjusted for digs after that scan. It assumes no new blocks grew.</p>
 <p>Inventory and loose item numbers are snapshots at the displayed times. Purple points appear only on entity readings with loose items. One point can represent a stack. The arrows step through individual events, including events sharing a timestamp. Time comes from the turtle’s UTC clock. Chest delivery excludes subsequent checks.</p>
</details>
<footer>Source files &nbsp; <span class="mono">harvest-before.csv</span> &nbsp;·&nbsp; <span class="mono">harvest.log</span> &nbsp;·&nbsp; <span id="eventCount"></span></footer>
</main>
<script id="source" type="application/json">__TELEMETRY__</script>
<script>
"use strict";
const $=id=>document.getElementById(id);
const {dock,blocks,events}=JSON.parse($("source").textContent);
const missing="—";
const total=obj=>Object.values(obj).reduce((n,x)=>n+x,0);
const seconds=ms=>ms==null ? missing : (ms/1000).toFixed(3)+" s";
const clock=ms=>String(Math.floor(ms/60000)).padStart(2,"0")+":"+((ms%60000)/1000).toFixed(3).padStart(6,"0");
const nice=id=>id.replace(/^minecraft:/,"").replaceAll("_"," ");
const set=(id,text)=>{$(id).textContent=text};
const finish=events.find(e=>e.event==="finish");
const delivery=events.find(e=>e.event==="delivered");
const last=events.at(-1), end=last.ms;
set("result", finish?.status==="PASS" ? "Turtle checks passed" : finish?.status==="FAIL" ? "Run failed" : "Partial log");
if(finish?.status==="PASS") $("result").className="ok";
set("delivery",seconds(delivery?.delivery_ms));
set("setup",seconds(finish?.setup_and_inference_ms));
set("work",seconds(finish?.physical_ms));
set("delivered",delivery ? total(delivery.items) : missing);
set("eventCount",events.length+" recorded events");
set("origin","X, Y and Z are measured in blocks relative to the starting dock at world coordinates "+dock.join(", ")+". Y is height. The chest sits one block below the dock.");
set("end",clock(end));
$("seek").max=end;

const colors={
 mangrove_log:"#844629",mangrove_leaves:"#398559",mangrove_roots:"#ba8738",
 muddy_mangrove_roots:"#725645",vine:"#5f961f",mangrove_propagule:"#228b92",moss_carpet:"#99a02f"
};
const color=id=>colors[id.split(":")[1]]||"#727c84";
const initial={};
for(const p of blocks) initial[p[3]]=(initial[p[3]]||0)+1;
function legend(label,cl,c) {
 const s=document.createElement("span"),mark=document.createElement("i");
 mark.className="dot "+cl;
 if(c) mark.style.setProperty("--color",c);
 s.append(mark,document.createTextNode(label)); $("key").append(s);
}
for(const id of Object.keys(initial).sort()) legend(nice(id).replace(/^mangrove /,""),"",color(id));
legend("Uncertain position","hollow");legend("Dock","dock");legend("Turtle path","route");
const firstDrop=events.findIndex(e=>e.event==="sense"&&e.items>0);
if(firstDrop>=0)legend("Loose items on reading","","#754eb8");
function line(parent,tag,text){
 const el=document.createElement(tag); el.textContent=text; parent.append(el);
}
const staged=Object.values(events.find(e=>e.event==="sense")?.drops||{}).find(d=>d.item==="minecraft:apple");
if(staged){
 $("control").hidden=false;
 set("control","Pickup test · The first scan found a staged apple in block XYZ "+[staged.x,staged.y,staged.z].join(", ")+
  (delivery?.items?.[staged.item]?". The delivered total includes that apple. It came from the test setup.":". It came from the test setup."));
}
const predictions=events.filter(e=>e.event==="prediction");
const choice=predictions.find(e=>e.accepted)||predictions.at(-1);
const bound=events.find(e=>e.event==="bound");
const trace=$("predictions");
set("modelCalls",predictions.length===1?"One inference at dock":predictions.length+" requests at dock");
set("prompt",choice?"“"+choice.request+"”":"No request was logged.");
const toolCount=bound?.schema?.split("\n").filter(Boolean).length-1;
set("modelNote",(toolCount>0?"TACT received "+toolCount+" tool definitions and the request above. ":"")+
  "Coordinates, inventory and subsequent sensor readings stayed with Lua.");
if(bound){
 line(trace,"p","Tool definitions · "+bound.schema_tokens+" tokens · Bound at "+clock(bound.ms)+
  (bound.bind_ms!=null?" in "+seconds(bound.bind_ms):""));
 line(trace,"pre",bound.schema);
}
for(const [i,e] of predictions.entries()){
 const inputs=e.input_ids?.length,outputs=e.output_ids?.length;
 line(trace,"p","Request "+(i+1)+" · "+(inputs??missing)+" tokens"+
  (bound&&inputs?" · "+(inputs+bound.schema_tokens)+" input tokens including tools":""));
 line(trace,"pre",e.request);
 line(trace,"p","Raw output · "+(outputs??missing)+" generated tokens · "+(e.accepted?"Accepted":"Rejected")+
  " at "+clock(e.ms)+" · "+seconds(e.inference_ms)+" for inference and validation");
 line(trace,"pre",e.raw);
 if(e.reason)line(trace,"p",e.reason);
}
if(predictions.length)line(trace,"p","The runner encodes the tool list and the request separately. Request counts include the <q> marker and newlines. Output counts exclude the end token. The turtle logs each request together with the result after validation. No per-token timestamps were recorded.");
else line(trace,"p","No prediction was recorded.");
if(finish?.reason) line($("predictions"),"p","Run stopped — "+finish.reason);

const callNames={mine_tree:"Mining",pickup:"Collecting",deposit:"Returning"};
const phases=[],stops=[];
let phase="Preparing";
events.forEach((e,i)=>{
 let label;
 if(e.event==="start") label="Start";
 if(e.event==="bound"){phase="Tools bound";label="Tools"}
 if(e.event==="prediction"){phase=e.accepted?"Plan accepted":"Plan rejected";label=e===choice?"Plan":("Attempt "+(predictions.indexOf(e)+1))}
 if(i===firstDrop) label="First loose items";
 if(e.event==="call"){ phase=callNames[e.name]||e.name; label=phase }
 if(e.event==="early_pickup") phase="Early collection";
 if(phase==="Early collection"&&e.event==="scan") phase="Mining";
 if(e.event==="returned"){phase="Unloading";label="At chest"}
 if(e.event==="delivered"){phase="Verifying";label="Delivered"}
 if(e.event==="finish"){phase=e.status==="PASS"?"Complete":"Stopped";label="End"}
 phases.push(phase);
 if(label){
   const button=document.createElement("button");
   button.textContent=label;
   button.onclick=()=>show(i,e.ms);
   button.title=clock(e.ms);
   $("jumps").append(button);
   stops.push({button,i});
 }
});
function state(index) {
 const s={removed:new Set(),path:[[0,0,0]],digs:0,moves:0,turns:0,left:{...initial}};
 for(let i=0;i<=index;i++){
  const e=events[i];
  if(e.event==="move"){s.path.push(e.pos);s.moves++}
  if(e.event==="turn")s.turns++;
  if(e.event==="dig"){
   s.digs++;s.removed.add(e.target.join(","));
   s.left[e.block]=Math.max(0,(s.left[e.block]||0)-1);
  }
  if(e.event==="scan"){s.left={...e.blocks};s.scan=e}
  if(e.event==="sense")s.sense=e;
  if(e.inventory)s.snapshot={ms:e.ms,items:e.inventory};
  if(e.event==="returned")s.snapshot=e;
  if(e.event==="delivered")s.transfer=e;
 }
 s.blocks=blocks.filter(p=>!s.removed.has(p.slice(0,3).join(",")));
 s.candidates={};
 for(const p of s.blocks)s.candidates[p[3]]=(s.candidates[p[3]]||0)+1;
 s.other=Object.entries(s.candidates).reduce((n,[id,k])=>n+Math.max(0,k-(s.left[id]||0)),0);
 return s;
}
function table(id,rows) {
 const body=$(id);body.replaceChildren();
 for(const [key,value] of rows){
   const tr=document.createElement("tr");line(tr,"th",key);line(tr,"td",value);body.append(tr);
 }
}
const dropPositions=e=>Object.values(e.drops||{}).map(d=>[d.x,d.y,d.z]);
const all=blocks.concat(events.map(e=>e.pos),events.flatMap(dropPositions),[[0,0,0]]);
const axis=i=>all.map(p=>p[i]);
const x0=Math.min(...axis(0))-1,x1=Math.max(...axis(0))+1,z1=Math.max(...axis(2))+1;
const y0=Math.min(...axis(1)),y1=Math.max(...axis(1))+1;
const project=([x,y,z])=>[.84*x+.58*z,.34*x-.49*z-y];
const corners=[];
for(const x of [x0,x1])for(const z of [0,z1])corners.push(project([x,y0,z]));
const projected=all.map(project).concat(corners,[project([x0,y1,0])]);
const u0=Math.min(...projected.map(p=>p[0])),u1=Math.max(...projected.map(p=>p[0]));
const v0=Math.min(...projected.map(p=>p[1])),v1=Math.max(...projected.map(p=>p[1]));

function draw(s,e){
 const canvas=$("chart"),w=canvas.clientWidth,h=canvas.clientHeight,ratio=window.devicePixelRatio||1;
 canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio);
 const g=canvas.getContext("2d");g.scale(ratio,ratio);
 const unit=Math.min((w-68)/(u1-u0),(h-48)/(v1-v0));
 const radius=Math.min(10,Math.max(3,.31*unit));
 const screen=p=>{
   const [u,v]=project(p);
   return [w/2+(u-(u0+u1)/2)*unit,h/2+(v-(v0+v1)/2)*unit];
 };
 function stroke(points,c,width){
  g.beginPath();g.moveTo(...screen(points[0]));
  for(let i=1;i<points.length;i++)g.lineTo(...screen(points[i]));
  g.strokeStyle=c;g.lineWidth=width;g.lineJoin="round";g.stroke();
 }
 function dot(p,r,bg,fg,width){
  g.beginPath();g.arc(...screen(p),r,0,2*Math.PI);
  g.fillStyle=bg;g.fill();g.strokeStyle=fg;g.lineWidth=width;g.stroke();
 }
 for(let x=x0;x<=x1;x++)stroke([[x,0,0],[x,0,z1]],"#d9e3e1",1);
 for(let z=0;z<=z1;z++)stroke([[x0,0,z],[x1,0,z]],"#d9e3e1",1);
 g.font="bold 12px system-ui";g.fillStyle="#50636a";
 for(const [letter,p,dx,dy] of [["+X",[x1,0,0],4,15],["+Y",[x0,y1,0],-6,-7],["+Z",[x0,0,z1],4,-6]]){
   stroke([[x0,0,0],p],"#afbfba",1.4);
   const [u,v]=screen(p);g.fillText(letter,u+dx,v+dy);
 }
 const order=p=>p[0]*.58-p[2]*.84+p[1]*.6;
 const sorted=s.blocks.filter(p=>s.left[p[3]]>0).sort((a,b)=>order(a)-order(b));
 for(const p of sorted) {
  const id=p[3],uncertain=s.left[id]<s.candidates[id];
  dot(p,radius,uncertain?"#ffffffcc":color(id)+"de",uncertain?color(id):"#ffffff",uncertain?1.6:1);
 }
 const [u,v]=screen([0,0,0]);
 g.fillStyle="#172c35";g.fillRect(u-9,v-9,18,18);
 stroke(s.path,"#fff9",4.7);stroke(s.path,"#c63f19ce",2.2);
 for(const p of dropPositions(e))dot(p,5.5,"#754eb8","white",1.7);
 if(e.event==="dig")dot(e.target,radius+2,"#ffffffaa","#c63f19",1.8);
 dot(e.pos,6.5,"#c63f19","white",2);
 canvas.setAttribute("aria-label",s.digs+" digs, "+s.moves+" moves. Turtle at "+e.pos.join(", ")+". "+s.other+" other blocks missing from surveys.");
}
let current=0;
function show(i,t){
 current=i;const e=events[i],s=state(i);
 const observed=choice&&i>=events.indexOf(choice);
 let plan="";
 if(observed&&choice.accepted){
  try {plan=JSON.parse(choice.raw).map(call=>call.name).join(" → ")} catch {plan=choice.raw}
 }
 set("plan",plan);
 set("modelStatus",!choice?"No result logged.":observed?
   (choice.accepted?"Plan accepted at ":"Plan rejected at ")+clock(choice.ms)+".":
   "Run summary shown above. The result is logged at "+clock(choice.ms)+".");
 for(const [reading,n,value,at] of [[s.scan,s.scan?.remaining,"seenBlocks","blockAt"],
  [s.sense,s.sense?.items,"seenLoose","looseAt"],
  [s.snapshot,s.snapshot&&total(s.snapshot.items),"seenBag","bagAt"]]){
   set(value,reading?n:missing);set(at,reading?clock(reading.ms):"Pending");
 }
 set("location","XYZ "+e.pos.join(", ")+" · "+s.moves+" moves · "+s.digs+" digs");
 $("seek").value=t;
 $("seek").setAttribute("aria-valuetext",clock(t));
 $("back").disabled=i===0;$("next").disabled=i===events.length-1;
 set("elapsed",clock(t));set("phase",phases[i]);
 set("activity",e.event==="dig"?"Dug "+nice(e.block)+" at "+e.target.join(", "):
  e.event==="sense"?e.items+" loose items on entity scan":
  e.event==="suck"?(e.ok?"Collected from ":"Pickup failed at ")+[e.target.x,e.target.y,e.target.z].join(", "):
  e.event==="call"?"Called "+e.name:("Event "+(i+1)+" · "+e.event.replaceAll("_"," ")));
 for(let k=0;k<stops.length;k++){
   const a=stops[k];a.button.setAttribute("aria-current",a.i<=i&&(!stops[k+1]||stops[k+1].i>i));
 }
 set("coords","XYZ  "+e.pos.join(", "));
 set("pose","Facing "+["south","west","north","east"][e.dir]+(s.scan?" · Fuel at "+clock(s.scan.ms)+"  "+s.scan.fuel:""));
 for(const k of ["digs","moves","turns"])set(k,s[k]);
 const measured=(e,n)=>e?n+" · "+clock(e.ms):missing;
 table("readings",[
   ["Starting blocks",blocks.length],
   ["Last block scan",measured(s.scan,s.scan?.remaining)],
   ["Other losses",s.scan?s.other:missing],
   ["Loose items",measured(s.sense,s.sense?.items)]
 ]);
 set("ambiguity",s.other?"Other losses count blocks absent at a scan without a matching dig.":"Readings update at each sensor check.");
 const cargo=s.transfer||s.snapshot;
 set("cargoTitle",s.transfer?"Transferred to chest":"Turtle inventory");
 set("cargoTime",cargo?clock(cargo.ms):missing);
 const rows=cargo?Object.entries(cargo.items).sort((a,b)=>b[1]-a[1]).map(([id,n])=>[staged&&id==="minecraft:apple"?"apple (staged)":nice(id),n]):[];
 if(cargo)rows.push(["Total items",total(cargo.items)]);
 table("cargo",rows);
 set("cargoNote",s.transfer?(s.snapshot.ms>=s.transfer.ms?"Final inventory · "+total(s.snapshot.items)+" items":"Transfer logged"):
  cargo?"Latest inventory snapshot":"Awaiting first inventory reading");
 draw(s,e);
}
$("seek").oninput=()=>{
 const t=Number($("seek").value);
 const i=events.findLastIndex(e=>e.ms<=t);
 show(Math.max(0,i),t);
};
$("back").onclick=()=>show(current-1,events[current-1].ms);
$("next").onclick=()=>show(current+1,events[current+1].ms);
window.addEventListener("resize",()=>draw(state(current),events[current]));
show(choice?events.indexOf(choice):0,choice?.ms??0);
</script></body></html>
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?",
                        default=Path(__file__).resolve().parents[2] / "evidence")
    directory = parser.parse_args().directory
    run = data(directory)
    encoded = json.dumps(run, separators=(",", ":")).replace("<", r"\u003c")
    output = directory / "telemetry.html"
    output.write_text(HTML.replace("__TELEMETRY__", encoded), encoding="utf-8")
    print(f"{output}: {len(run['blocks'])} starting blocks, {len(run['events'])} events")


if __name__ == "__main__":
    main()
