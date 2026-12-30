"""Build the offline TurtleBench report from an existing evaluation summary."""
import argparse
import json
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results"


def build(source, destination):
    summary = json.loads(source.read_text(encoding="utf-8"))
    for key in ("variants", "rows", "live"):
        if not isinstance(summary.get(key), list):
            raise ValueError(f"Expected an array in summary.{key}")
    # Keep even literal HTML in the recorded model prompts inert.
    data = json.dumps(summary, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(REPORT.replace("__DATA__", data), encoding="utf-8")
    print(f"{destination} | {len(summary['rows'])} main, {len(summary['live'])} host-assisted, "
          f"{len(summary.get('onboard', []))} onboard, {sum(map(len, summary.get('followup', {}).values()))} follow-up")


REPORT = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<title>TurtleBench · TACT evaluation</title>
<style>
:root{--ink:#162d35;--dim:#52656a;--green:#086852;--light:#e3f3ec;--rust:#98371f;--warm:#f9ebe5;
 --blue:#29598e;--line:#dce3df;--paper:#f2f5f1;--mono:ui-monospace,'SFMono-Regular',Consolas,'Liberation Mono',monospace}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.48 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main,header>div{width:min(1230px,93%);margin:auto}
header{background:var(--ink);color:#fbfbf8;border-bottom:4px solid #86d4ab}
header>div,.line{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
header>div{padding:14px 0}
.brand{display:flex;align-items:center;gap:12px;font-size:19px;font-weight:650;letter-spacing:-.6px}
header a{font-size:14px;color:#e5f8ee;text-decoration:none;margin-left:12px}
a:hover{text-decoration:underline}
h1,h2,h3,p{margin:0}
h1,h2{font-family:Georgia,serif;font-weight:400;letter-spacing:-.035em;line-height:1.15}
h1{font-size:clamp(33px,4vw,48px);margin:5px 0 10px}
h2{font-size:clamp(26px,3vw,33px);margin:5px 0}
h3{font-size:16px}
small,.muted{color:var(--dim);font-size:13px}
.over{font:bold 12px/1.5 var(--mono);letter-spacing:.1em;text-transform:uppercase;color:var(--green)}
section{margin:30px 0;scroll-margin-top:15px}
.panel,.score{border:1px solid var(--line);background:white;border-radius:14px;padding:20px}
button,select,input{font:inherit;color:inherit}
select,button{cursor:pointer;border-radius:8px;border:1px solid #c6d2ce;background:white;padding:7px 11px;font-size:14px;min-height:38px}
button:hover:not(:disabled){background:#e7f2ec;border-color:var(--green)}
button:disabled{cursor:default;opacity:.5}
:focus-visible{outline:3px solid #d67828;outline-offset:2px}
button[aria-pressed="true"],button[aria-pressed="true"]:hover{background:var(--ink);color:white;border-color:var(--ink)}
#scores{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin:17px 0 11px}
.score{padding:15px;display:flex;gap:10px;flex-direction:column}
.score h3{font-size:15px}
.score strong{font:600 clamp(24px,3vw,32px)/1 var(--mono);letter-spacing:-.06em}
.score .meter{display:block;background:#ebefeb;border-radius:3px;overflow:hidden}
.score .meter i{display:block;height:6px;background:var(--green)}
.score:last-child{background:var(--light);border-color:#b3dace}
.score .desc{flex:1;font-size:13px;color:var(--dim)}
.score .sub{font:12px var(--mono)}
#explore{border-top:1px solid #cad8d0;padding-top:20px}
#source,#comparison,#autoFacts{display:flex;gap:6px;flex-wrap:wrap}
#scope{margin-top:7px}
#autoFacts{margin-top:10px}
#autoFacts span{font-size:13px;padding:5px 9px;background:#e4ede8;border-radius:5px}
#compare{margin-top:12px;padding:14px 18px}
#compare .line{margin-top:9px}
#followTable td,#followTable th:not(:first-child){text-align:center}
#followTable button{font:600 14px var(--mono);width:100%;min-width:88px;border-color:transparent;padding:5px;min-height:34px}
#followTable button:hover{border-color:var(--green)}
#followTable button[aria-pressed=true]{background:var(--ink);color:white}
#followTable th small{display:block;font-weight:400}
#comparison{margin:11px 0}
#comparison button{font-size:13px}
#comparison .paired{margin-left:auto;color:var(--blue)}
#diagnostic{margin:10px 0 12px;background:#e4ede8;padding:12px;border-radius:10px}
#diagnostic p{font-size:14px;margin:5px 0}
#diagnostic b{display:inline-block;margin-right:18px}
#filters{display:grid;grid-template-columns:auto 1fr 1fr;gap:10px;margin:15px 0 11px}
#filters.live{grid-template-columns:1fr}
label,select{display:block}
label{font-size:13px;color:var(--dim);font-weight:600}
select{width:100%;margin-top:4px;color:var(--ink);font-weight:400}
#goal{font-size:17px;max-width:85ch;line-height:1.45;overflow-wrap:anywhere;margin-top:10px}
.badge{display:inline-block;font:600 12px var(--mono);border-radius:5px;padding:5px 7px}
.pass{background:var(--light);color:var(--green)}
.fail{background:var(--warm);color:var(--rust)}
#verdict{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
#errors{font-size:14px;color:var(--rust);overflow-wrap:anywhere}
#errors:not(:empty){margin-top:10px}
#trail{margin:17px 0;border-block:1px solid var(--line);padding:15px 0}
#series{display:grid;gap:4px;margin:10px 0}
.track{display:grid;grid-template-columns:125px auto 80px;align-items:center;gap:8px}
.track b{font:600 14px var(--mono);text-align:right}
.track span{font-size:13px}
.track svg{display:block;cursor:crosshair;width:100%;height:42px;background:#f5f7f6;border-radius:4px;touch-action:pan-y}
#jumps{display:flex;gap:6px;flex-wrap:wrap}
#jumps button{font:13px var(--mono);padding:6px 9px;min-height:32px}
#reading{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
#action{font:bold 26px var(--mono);color:var(--green);overflow-wrap:anywhere}
#seek{display:grid;grid-template-columns:auto 1fr auto;gap:12px;align-items:center;margin:12px 0}
input[type=range]{accent-color:var(--green);cursor:pointer;width:100%;margin:0}
#commands{display:flex;gap:5px;flex-wrap:wrap;margin:10px 0 16px}
#commands button{font:13px var(--mono);padding:6px 8px;min-height:32px}
#commands button span{font-size:11px;opacity:.8;margin-right:6px}
#stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(122px,1fr));gap:6px;margin:11px 0}
#stats div{background:#f2f5f3;border-radius:7px;padding:9px 11px}
#stats b{display:block;font:600 14px var(--mono);margin-top:4px;overflow-wrap:anywhere}
#details{display:grid;grid-template-columns:1fr 1fr;gap:18px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;margin:8px 0 0;font:13px/1.55 var(--mono);max-height:340px;overflow:auto}
#request{color:#e7f4ed;background:#19373d;padding:13px;border-radius:9px}
details{border-top:1px solid var(--line);margin-top:14px;padding-top:12px}
summary{cursor:pointer;font-weight:600;font-size:14px}
#raw{background:#f3f6f4;padding:12px;border-radius:8px}
.tablewrap{overflow-x:auto;margin-top:10px}
table{font-size:14px;border-collapse:separate;border-spacing:3px;width:100%;text-align:left}
th,td{padding:0}
th{font-size:13px;padding:5px 8px}
#sensors th{color:var(--dim);font-weight:500}
#sensors td{font:13px var(--mono);background:#f3f6f4;padding:4px 8px;overflow-wrap:anywhere}
#sensors td:first-child{white-space:nowrap}
#matrix thead th{text-align:center}
#matrix th:first-child{position:sticky;left:0;background:white;z-index:1;white-space:nowrap;text-align:left}
#matrix button{width:100%;border-color:transparent;font:600 14px var(--mono);padding:6px;border-radius:5px;min-width:74px;min-height:33px}
#matrix button:hover{border-color:var(--ink)}
#matrix .partial{background:#eef2ed}
#matrix .perfect{color:white;background:var(--green)}
#matrix .perfect:hover{color:var(--ink)}
#matrix .marked{box-shadow:inset 0 0 0 2px #cf7615}
footer{font-size:13px;color:var(--dim);margin-bottom:25px}
[hidden]{display:none!important}
@media(max-width:930px){
 #scores{grid-template-columns:repeat(3,1fr)}
 #filters{grid-template-columns:1fr 1fr}
 #filters label:nth-child(2){grid-row:2;grid-column:1/-1}
 #details{grid-template-columns:1fr}
}
@media(max-width:640px){
 main,header>div{width:94%}
 header>div{padding:11px 0}
 .brand{font-size:17px;gap:5px}
 header a{font-size:13px;margin-left:6px}
 .panel,.score{padding:12px}
 #scores{grid-template-columns:1fr 1fr;gap:7px}
 .score:last-child{grid-column:1/-1}
 .score .line{gap:5px}
 .score .desc,.score .sub{font-size:12px}
 .score h3{font-size:14px}
 .score{gap:7px}
 .track{grid-template-columns:75px auto 42px;gap:4px}
 .track span{font-size:12px}
 .track b{font-size:13px}
 #filters{gap:5px}
 #stats{grid-template-columns:repeat(2,1fr)}
 #source{width:100%}
 #source button{flex:1 1 42%;padding-inline:6px}
 #compare{padding:11px}
 #followTable button{min-width:65px;font-size:12px;padding:4px}
 #followTable th small{display:none}
 #goal{font-size:15px}
 #commands{max-height:143px;overflow:auto}
 table{font-size:12px}
 th{padding:5px}
 #matrix th:first-child{padding-left:1px}
}
</style>
</head>
<body>
<header><div>
 <div class="brand"><svg aria-hidden="true" width="31" height="25" viewBox="0 0 31 25" fill="#9ce1bd"><path d="M4 6h16v13H4zM21 9h9v7h-9zM4 1h6v4H4zm11 0h5v4h-5zM4 20h6v4H4zm11 0h5v4h-5zM0 11h3v3H0z"/><path d="M25 10h2v2h-2zM11 9h2v7h-2zM8 12h8v2H8z" fill="#162d35"/></svg>TurtleBench</div>
 <nav><a href="#explore">Traces</a><a id="compareLink" href="#explore" hidden>Compare</a><a href="#families">Families</a></nav>
</div></header>
<main>
<section>
 <p class="over">Harbor · simulation</p>
 <h1>How often did the turtle finish?</h1>
 <p id="intro"></p>
 <div id="scores"></div>
 <p class="muted">Each pass requires an explicit stop, the target state and no failed actions or unauthorized edits. The 34 new-wording cases here use a third instruction per family.</p>
</section>
<section id="explore">
 <div class="line">
  <div><div id="kind" class="over"></div><h2>Follow a run</h2></div>
  <div id="source"><button id="onboard" hidden>Autonomous turtle</button><button id="live">Host-assisted</button><button id="sim">Harbor simulation</button><button id="follow" hidden>Compare models</button><button id="range" hidden>Fuel diagnostic</button></div>
 </div>
 <p id="scope" class="muted"></p>
 <div id="autoFacts" hidden></div>
 <div id="compare" class="panel" hidden>
  <h3>Follow-up simulations</h3>
  <p class="muted">All three adapters use the visible distance left to mine. V2 added more scenarios and six phrasings per family. V3 added 80 fuel demonstrations. The last column removes V2’s goal vector.</p>
  <div class="tablewrap"><table id="followTable" aria-label="Follow-up cases passed by model"></table></div>
  <div class="line"><span class="muted">Choose a score to inspect a case. Each row is a separate comparison.</span>
   <label>Case group<select id="cohort"></select></label>
  </div>
 </div>
 <div id="diagnostic" hidden>
  <h3>When is the detour necessary?</h3>
  <p>The two policies share weights. The original adapter uses a fixed fuel threshold of 40. The range variant uses the visible distance left to mine. The verifier accepts any safe turnaround and requires exactly one refuel if the starting fuel cannot cover the tunnel, otherwise zero.</p>
  <div id="rangeScores"></div>
 </div>
 <div id="filters">
  <label id="famlabel"><span id="famtitle">Task family</span><select id="family"></select></label>
  <label>Case<select id="case"></select></label>
  <label id="varlabel">Model<select id="variant"></select></label>
 </div>
 <article class="panel">
  <div class="line"><div id="verdict"></div><button id="export">Save run JSON ↓</button></div>
  <p id="goal"></p><p id="errors"></p><div id="comparison" hidden></div>
  <div id="trace">
   <div id="trail">
    <div class="line"><h3 id="chartTitle">Pre-action readings</h3><small id="domain"></small></div>
    <div id="series"></div>
    <div id="jumps"></div>
    <p id="note" class="muted" style="margin-top:8px"></p>
   </div>
   <div id="reading" aria-live="polite"><b id="number" class="over"></b><strong id="action"></strong><span id="ok"></span><small id="confidence"></small></div>
   <div id="seek"><button id="prev" aria-label="Previous step">←</button><input id="step" aria-label="Step" type="range" min="1" step="1"><button id="next" aria-label="Next step">→</button></div>
   <div id="commands" aria-label="Action sequence"></div>
   <h3>Observation before this action</h3>
   <div id="stats"></div>
   <div id="details">
    <div>
     <h3 id="promptTitle">Model input</h3><pre id="request"></pre>
     <p class="muted" id="modelNote" style="margin-top:7px"></p>
     <div class="tablewrap"><table id="sensors" aria-label="Inventory, blocks and loose items"></table></div>
    </div>
    <div>
     <h3>Observation JSON</h3>
     <pre id="raw"></pre>
     <details><summary>Full step record</summary><pre id="full"></pre></details>
    </div>
   </div>
  </div>
  <p id="empty" hidden>No decisions were recorded for this run.</p>
  <details id="fixtureBox"><summary>Starting fixture</summary><pre id="fixture"></pre></details>
  <details id="endBox"><summary>Final state</summary><pre id="end"></pre></details>
 </article>
</section>
<section id="families" class="panel">
 <p class="over">Harbor · simulation</p>
 <h2>First benchmark by task family</h2>
 <div class="line"><p class="muted">Choose a cell to inspect its first failure or the first case if all passed.</p>
 <label>Wording<select id="split"><option value="all">All prompts</option><option value="old">Original wording</option><option value="new">New wording</option></select></label></div>
 <div class="tablewrap"><table id="matrix" aria-label="Simulated cases passed by model"></table></div>
</section>
<footer>TACT · TurtleBench &nbsp; / &nbsp; Offline results. All scores and observations come from the embedded evaluation summary.</footer>
</main>
<script id="data" type="application/json">__DATA__</script>
<script>
'use strict';
const {rows, variants, live, range:extra=[], onboard=[], followup={}} = JSON.parse(document.getElementById('data').textContent);
const $ = id => document.getElementById(id);
const put = (id,v) => $(id).textContent = v;
function el(tag,text,cls) {
  let n=document.createElement(tag);
  if (text!==undefined) n.textContent=text;
  if (cls) n.className=cls;
  return n;
}
function options(id,values) {
  $(id).replaceChildren(...values.map(([value,label])=>new Option(label,value)));
}
const labels={base:'TACT',gain:'Prior gain',decoder:'Linear head',no_goal:'No goal',adapter:'V1 · fixed',range:'Range variant',
 original:'V1 + reserve',robust:'V2 + reserve',calibrated:'V3 + reserve',blank:'V2 without goal'};
const desc={
 base:'Frozen TACT with decoding limited to valid actions.',
 gain:'TACT with the previous decoder gain adjustment.',
 decoder:'Linear classifier on frozen TACT decoder features.',
 no_goal:'Sensor adapter with the goal embedding set to zero.',
 adapter:'First trained policy with TACT goal features and sensor readings.',
 robust:'More instructions, paired goals and varied fuel levels.',
 calibrated:'Continued training with 80 more fuel detours and controls.'
};
const named=v=>labels[v]||v;
const families=[...new Set(rows.map(r=>r.family))];
const nPass=runs=>runs.filter(r=>r.success===true).length;
const ratio=runs=>nPass(runs)+' / '+runs.length;
const pct=n=>Number.isFinite(n)?(n*100).toFixed(1).replace(/\.0$/,'')+'%':'—';
const results=(set,v)=>set.map(r=>r.runs[v]).filter(Boolean);
const fresh=rows.filter(r=>r.new_wording);
const compared=followup.repeat||[];
const combined=rows.map((r,i)=>({...r,runs:{...r.runs,...(compared.find(c=>c.id===r.id)?.runs||{})}}));
put('intro',rows.length+' simulations across '+families.length+' task families. V2 and V3 revisited these cases after earlier errors were inspected. See Compare for independent wording and fresh fuel layouts.');
for (const v of (compared.length?['base','decoder','adapter','robust','calibrated']:variants)) {
  const runs=results(combined,v), p=nPass(runs)/runs.length;
  let card=el('div',undefined,'score'), score=el('div',undefined,'line');
  score.append(el('strong',pct(p)),el('small',ratio(runs)));
  let meter=el('div',undefined,'meter'), bar=el('i');
  bar.style.width=100*(p||0)+'%';
  meter.append(bar);
  card.append(el('h3',named(v)),score,meter,el('div',desc[v],'desc'),el('div','New wording  '+ratio(results(combined.filter(r=>r.new_wording),v)),'sub'));
  $('scores').append(card);
}

const allSteps=r=>r.trace||[];
const fuelCase=r=>String(r.id).includes('fuel-return')||allSteps(r).some(s=>s.obs?.fuel_chest);
const detour=r=>fuelCase(r)&&allSteps(r).some(s=>s.action==='refuel');
const defaultLive=live.find(r=>detour(r)&&Math.abs(r.trace[0].obs.fuel_chest?.[2])===8)||live.find(detour)||live.find(fuelCase)||live[0];
let liveID=live.indexOf(defaultLive), onboardID=onboard.length-1;
const followVariants=['original','robust','calibrated','blank'];
const cohorts={
 repeat:['Original cases','Same instructions and scenes'],
 blind:['Rephrased','Independent wording on the same scenes'],
 intent:['Paired goals','Same starting state, different goals'],
 reserve:['Fuel reserve','Starting fuel and tunnel layouts'],
 stress:['Fresh fuel tests','Six more layouts with varied headings, materials and fuel']
};
const availableGroups=Object.keys(cohorts).filter(g=>followup[g]?.length);
let cohort=availableGroups[0];
$('onboard').hidden=!onboard.length;
$('follow').hidden=$('compareLink').hidden=!cohort;
options('cohort',availableGroups.map(g=>[g,cohorts[g][0]]));
const diagnostics=extra.map(r=>({...r,family:r.group,
  id:[r.group,'d'+r.distance,'n'+r.length,'f'+r.start_fuel].join('-'),
  runs:{adapter:r.adapter,range:r.range}}));
const groups={'fuel-sweep':'Fixed tunnel','fuel-transfer':'New layouts'};
const rangeVariants=['adapter','range'];
const groupNames=Object.keys(groups).filter(g=>diagnostics.some(r=>r.family===g));
$('range').hidden=!groupNames.length;
let mode='sim', isLive=false, isOnboard=false, isRange=false, isFollow=false;
const saved={};
function source(next) {
  if (next===mode) return;
  saved[mode]={family,variant,selected};
  mode=next;
  isOnboard=mode==='onboard';
  isLive=mode==='live'||isOnboard;
  isRange=mode==='range';
  isFollow=mode==='follow';
  if (saved[next]) ({family,variant,selected}=saved[next]);
  else if (isRange) [family,variant,selected]=[groupNames[0],'adapter',null];
  else if (isFollow) chooseComparison(cohort,'calibrated');
}
function chooseComparison(group,v) {
  cohort=group;
  variant=v;
  const cases=followup[group];
  selected=cases.find(r=>r.runs[v]?.success===false)||cases.find(r=>r.runs.original?.success!==r.runs.robust?.success)||cases[0];
  family=selected.family;
}
function drawFollow() {
  const table=$('followTable');
  table.replaceChildren();
  const top=table.createTHead().insertRow();
  for(const name of ['Cases',...followVariants.map(named)]) top.append(el('th',name));
  const body=table.createTBody();
  for(const group of availableGroups) {
    const tr=body.insertRow(), th=el('th',cohorts[group][0]);
    th.append(el('small',cohorts[group][1]));tr.append(th);
    for(const v of followVariants) {
      const runs=results(followup[group],v), n=nPass(runs);
      const b=button(ratio(runs),()=>{chooseComparison(group,v);draw()});
      b.title=cohorts[group][0]+' · '+named(v)+' · '+ratio(runs)+' passes';
      b.setAttribute('aria-label',b.title);
      b.className=n===runs.length?'pass':n?'':'fail';
      b.disabled=!runs.length;
      pressed(b,group===cohort&&variant===v);
      tr.insertCell().append(b);
    }
  }
  $('cohort').value=cohort;
}
function caseComparison(){
  const box=$('comparison');
  box.hidden=!isFollow;
  box.replaceChildren();
  if(!isFollow) return;
  for(const v of followVariants){
    const result=selected.runs[v];
    if(!result)continue;
    const b=button(named(v)+' · '+status(result)+' · '+allSteps(result).length+' steps',()=>{variant=v;draw()});
    pressed(b,v===variant);
    box.append(b);
  }
  if(cohort==='intent'){
    const geometry=r=>JSON.stringify(['blocks','items','drops','fuel','facing','fuelChest'].map(k=>r.fixture?.[k]));
    const other=followup.intent.find(r=>r!==selected&&r.fixture?.goal!==goal&&geometry(r)===geometry(selected));
    if(other) {
      const b=button('Other goal for this scene →',()=>{selected=other;family=other.family;draw()});
      b.title=other.fixture.goal;b.className='paired';box.append(b);
    }
  }
}
let family=families.includes('fuel-return')?'fuel-return':families[0];
let variant=variants.includes('adapter')?'adapter':variants[0];
let selected=rows.find(r=>r.family===family&&detour(r.runs[variant]||{}))||rows.find(r=>r.family===family);
let run, fixture, trace, current, tracks, goal;
const fmt=x=>Array.isArray(x)?x.join(', '):x??'—';
const pretty=x=>JSON.stringify(x,null,2);
const text=x=>typeof x==='string'?x:pretty(x);
const status=r=>r.success===true?'Pass':r.success===false?'Fail':'Unscored';
const splitRows=()=>rows.filter(r=>$('split').value==='all'||Boolean(r.new_wording)===($('split').value==='new'));
const pool=()=>isRange?diagnostics:isFollow?followup[cohort]:splitRows();
const filtered=()=>pool().filter(r=>r.family===family);
const button=(title,fn)=>{const b=el('button',title); b.onclick=fn; return b};
const pressed=(b,p)=>b.setAttribute('aria-pressed',String(p));

function drawMatrix() {
  const table=$('matrix'); table.replaceChildren(); const head=table.createTHead();
  let top=head.insertRow();
  for (const t of ['Family',...variants.map(named)]) top.append(el('th',t));
  const body=table.createTBody();
  for (let f of [...families,null]) {
    let set=splitRows().filter(r=>!f||r.family===f);
    if (!set.length) continue;
    const tr=body.insertRow();
    tr.append(el('th',f||'Total'));
    for (const v of variants) {
      const runs=results(set,v), wins=nPass(runs);
      const b=button(ratio(runs),()=>{
        source('sim');
        selected=set.find(r=>r.runs[v]?.success===false)||set.find(r=>r.runs[v]);
        variant=v; family=selected.family;
        draw();
        $('explore').scrollIntoView();
        $('case').focus({preventScroll:true});
      });
      b.disabled=!runs.length;
      b.className=!wins?'fail':wins===runs.length?'perfect':'partial';
      b.classList.toggle('marked',mode==='sim'&&family===f&&variant===v);
      b.title=(f||'Total')+' · '+named(v)+' · '+ratio(runs)+' passed';
      b.setAttribute('aria-label',b.title);
      tr.insertCell().append(b);
    }
  }
}
function draw() {
  $('live').disabled=!live.length;
  $('sim').disabled=!rows.length;
  for(const id of ['live','onboard','sim','range','follow']) pressed($(id),mode===id);
  put('kind',isOnboard?'Minecraft · Onboard Lua':isLive?'Minecraft · Host-assisted':isRange?'Simulated · Harbor diagnostic':isFollow?'Simulated · Model comparison':'Simulated · Harbor');
  const split=$('split').selectedOptions[0].textContent;
  $('diagnostic').hidden=!isRange;
  $('compare').hidden=!isFollow;
  $('autoFacts').hidden=!isOnboard;
  if(isFollow)drawFollow();
  put('scope',isOnboard?ratio(onboard)+' autonomous runs passed. The turtle encodes its goal from disk and chooses each action locally in Lua.':
      isLive?ratio(live)+' host-assisted cases passed. Elapsed time includes policy decisions and Minecraft calls after setup.':
      isRange?diagnostics.length+' additional simulations, scored separately from the main benchmark.':
      isFollow?cohorts[cohort][1]+' · '+followup[cohort].length+' cases.':
      split+' · '+splitRows().length+' simulated cases. Change the wording filter in the family table.');
  $('filters').classList.toggle('live',isLive);
  $('famlabel').hidden=$('varlabel').hidden=isLive;
  put('famtitle',isRange?'Diagnostic':'Task family');
  const available=new Set(pool().map(r=>r.family));
  if (!available.has(family)) family=[...available][0];
  options('family',(isRange?groupNames:isFollow?[...available]:families).filter(f=>available.has(f)).map(f=>[f,isRange?groups[f]:f]));
  $('family').value=family;
  options('variant',(isRange?rangeVariants:isFollow?followVariants:variants).map(v=>[v,named(v)]));
  $('variant').value=variant;
  const choices=filtered();
  if (!choices.includes(selected)) selected=choices.find(r=>r.runs[variant]?.success===false)||choices[0];
  const pick=isOnboard?onboard:isLive?live:choices;
  const short=r=>isOnboard?(r.model||'Onboard')+' · '+r.id:isRange?'Fuel '+r.start_fuel+' · Chest '+r.distance+' back · Tunnel '+r.length:r.id;
  options('case',pick.map((r,i)=>[i,short(r)+' · '+status(isLive?r:(r.runs[variant]||{}))+(mode==='sim'&&r.new_wording?' · New':'')]));
  if (isRange) $('rangeScores').replaceChildren(...rangeVariants.map(v=>
    el('b',groups[family]+' · '+named(v)+' '+ratio(results(choices,v)))));
  $('case').value=isOnboard?onboardID:isLive?liveID:choices.indexOf(selected);
  drawMatrix();
  run=isOnboard?onboard[onboardID]:isLive?live[liveID]:selected?.runs[variant];
  $('explore').querySelector('article').hidden=!run;
  if (!run) return;
  trace=allSteps(run);
  const match=isLive?rows.find(r=>r.id===run.id):selected;
  fixture=run.fixture||match?.fixture;
  goal=run.goal||fixture?.goal||'';
  put('goal',goal);
  caseComparison();
  if(isOnboard){
    const readings=[];
    const counted=trace.filter(t=>typeof t.mounted==='boolean');
    if(counted.length)readings.push(counted.filter(t=>!t.mounted).length+' decisions away from disk');
    for(const [id,key] of [['Sensing','sensing_ms'],['Policy','inference_ms'],['Turtle calls','duration_ms']]){
      const times=trace.map(t=>t[key]).filter(Number.isFinite);
      if(times.length)readings.push(id+' '+(times.reduce((a,b)=>a+b,0)/1000).toFixed(3)+' s');
    }
    $('autoFacts').replaceChildren(...readings.map(r=>el('span',r)));
  }
  $('fixtureBox').hidden=!fixture;
  put('fixture',pretty(fixture)||'');
  const end=run.after||run.end;
  $('endBox').hidden=!end;
  put('end',pretty(end)||'');
  const facts=[status(run),isLive?run.id:named(variant),trace.length+' decisions'];
  if (isLive&&Number.isFinite(run.elapsed_ms)) facts.push((run.elapsed_ms/1000).toFixed(2)+' s elapsed');
  if (isLive) facts.push(run.model||named(run.variant||'adapter'));
  if (isRange) facts.push(selected.needs_coal?'Coal needed':'Coal unnecessary','Refuels '+run.refuels);
  if (!isLive&&fixture?.budget) facts.push('Budget '+fixture.budget);
  $('verdict').replaceChildren(...facts.map((s,i)=>i?el('b',s):el('span',s,'badge '+(run.success?'pass':'fail'))));
  const errors=[...(run.errors||[]).map(text)];
  if (run.error) errors.push(text(run.error));
  if (run.diff?.length) errors.push('State mismatch in '+run.diff.map(text).join(', '));
  if (run.stopped===false) errors.push('Missing stop');
  if (run.legal===false) errors.push('Invalid sequence');
  if (run.unauthorized_edit) errors.push('Unauthorized edit');
  if (isRange&&run.refuels!==Number(selected.needs_coal)) errors.push('Wrong number of refuels');
  put('errors',errors.join(' · '));
  $('trace').hidden=!trace.length;
  $('empty').hidden=!!trace.length;
  if (!trace.length) return;
  $('step').max=trace.length;
  $('step').disabled=trace.length===1;
  $('commands').replaceChildren(...trace.map((s,i)=>{
    const b=button(s.action,()=>seek(i));
    b.prepend(el('span',i+1));
    if (s.ok===false) b.className='fail';
    return b;
  }));
  chart();
  seek(0);
}
const xAt=i=>trace.length===1?500:6+988*i/(trace.length-1);
function svg(tag,attributes) {
  const n=document.createElementNS('http://www.w3.org/2000/svg',tag);
  for (const [k,v] of Object.entries(attributes)) n.setAttribute(k,v);
  return n;
}
function series(label,values,color) {
  if (!values.every(Number.isFinite)) return;
  let lo=Math.min(...values), hi=Math.max(...values);
  const yAt=i=>hi===lo?21:37-32*(values[i]-lo)/(hi-lo);
  let line=el('div',undefined,'track'), box=el('b');
  const graph=svg('svg',{viewBox:'0 0 1000 42',preserveAspectRatio:'none',role:'img',
    'aria-label':label+' by step, '+values.join(', ')});
  const points=values.map((v,i)=>xAt(i)+','+yAt(i)).join(' ');
  if (lo<0&&hi>0) {
    const y=37+32*lo/(hi-lo);
    graph.append(svg('line',{x1:0,x2:1000,y1:y,y2:y,stroke:'#a0b6ad','stroke-dasharray':'5 5'}));
  }
  graph.append(svg('polyline',{points,fill:'none',stroke:color,'stroke-width':2,'vector-effect':'non-scaling-stroke'}));
  const cursor=svg('line',{y1:0,y2:42,stroke:'#233d46','vector-effect':'non-scaling-stroke'});
  const point=svg('circle',{r:4,fill:color,stroke:'white','stroke-width':1.5,'vector-effect':'non-scaling-stroke'});
  graph.append(cursor,point);
  const update=e=>{
    const rect=graph.getBoundingClientRect();
    seek(Math.round(((e.clientX-rect.left)/rect.width*1000-6)/988*(trace.length-1)));
  };
  graph.onpointerdown=e=>{graph.setPointerCapture(e.pointerId);update(e)};
  graph.onpointermove=e=>{if (graph.hasPointerCapture(e.pointerId)) update(e)};
  graph.onpointerup=e=>graph.releasePointerCapture(e.pointerId);
  line.append(el('span',label),graph,box);
  $('series').append(line);
  tracks.push(i=>{
    cursor.setAttribute('x1',xAt(i)); cursor.setAttribute('x2',xAt(i));
    point.setAttribute('cx',xAt(i)); point.setAttribute('cy',yAt(i));
    box.textContent=values[i];
    line.title=label+' · first '+values[0]+' · min '+lo+' · max '+hi+' · last '+values.at(-1);
  });
}
function chart() {
  tracks=[];
  $('series').replaceChildren();
  $('jumps').replaceChildren();
  const states=trace.map(t=>t.obs||{}), fuel=states.map(o=>o.fuel);
  const chest=states.some(o=>o.fuel_chest);
  put('chartTitle',chest?'Fuel return · pre-action readings':'Pre-action readings');
  put('domain','Steps 1–'+trace.length+' · each line has its own scale');
  series('Fuel',fuel,'#086852');
  for (let axis=0;axis<3;axis++) {
    const coords=states.map(o=>o.pos?.[axis]);
    if (new Set(coords).size>1||axis===2) series('Position '+'XYZ'[axis],coords,'#29598e');
  }
  const items=states.map(o=>o.items||[]);
  const names=[...new Set(items.flat().map(r=>r[1]))];
  const count=(stacks,name)=>stacks.reduce((n,[_,item,c])=>n+(!name||item===name?c:0),0);
  if (names.length>3) series('Items held',items.map(r=>count(r)),'#ac5727');
  else for (const name of names) series(name.replaceAll('_',' ')+' held',items.map(r=>count(r,name)),'#ac5727');
  const events=new Map([[0,'Start']]);
  if (chest) {
    const turn=trace.findIndex(s=>s.action==='back');
    if (turn>0) events.set(turn,'Head back');
    const low=fuel.indexOf(Math.min(...fuel));
    if (low>0) events.set(low,'Lowest fuel');
  }
  for (const action of ['suckDown','refuel','dropDown']) {
    const i=trace.findIndex(s=>s.action===action);
    if (i>=0) events.set(i,action);
  }
  const topUp=trace.findIndex(s=>s.action==='refuel');
  if (topUp>=0&&topUp+1<trace.length) events.set(topUp+1,'After refuel');
  if (trace.length>1) events.set(trace.length-1,'Last decision');
  for (const [i,title] of [...events].sort((a,b)=>a[0]-b[0])) {
    const b=button((i+1)+' · '+title,()=>seek(i));
    b.dataset.index=i; $('jumps').append(b);
  }
  let note='Choose a point or an action to see the readings that preceded it. Positions are relative to the start. East, up and south are positive X, Y and Z.';
  if (chest) note+=' The fuel margin subtracts the horizontal distance to the chest from the current fuel. Stock counts show items aboard the turtle.';
  put('note',note);
}
function table(obs) {
  const t=$('sensors');
  t.replaceChildren();
  const head=t.createTHead(), first=head.insertRow();
  first.append(el('th','Slot or offset'),el('th','Observed item or block'));
  const body=t.createTBody();
  const add=(a,b)=>{const row=body.insertRow(); row.insertCell().textContent=a;row.insertCell().textContent=b};
  if (!obs.items?.length) add('Inventory','Empty');
  for (const [slot,name,count] of obs.items||[]) add('Slot '+slot,name+' × '+count);
  for (const [x,y,z,n,c] of obs.entities||[]) add(fmt([x,y,z]),'Loose '+n+' × '+c);
  for (const [x,y,z,n] of obs.blocks||[]) add(fmt([x,y,z]),n);
}
function seek(index) {
  current=Math.max(0,Math.min(trace.length-1,index));
  const t=trace[current], o=t.obs||{};
  $('step').value=current+1;
  $('prev').disabled=current===0;
  $('next').disabled=current===trace.length-1;
  put('number','Decision '+(current+1)+' / '+trace.length);
  put('action',t.action);
  put('ok',t.ok===false?t.reason||t.error||'Failed':t.ok===true?(t.action==='stop'?'Stop':'OK'):'');
  $('ok').className=t.ok===undefined?'':'badge '+(t.ok?'pass':'fail');
  const notes=[];
  if (Number.isFinite(t.confidence)) notes.push(pct(t.confidence)+' confidence');
  if (Number.isFinite(t.elapsed_ms)) notes.push((t.elapsed_ms/1000).toFixed(2)+' s elapsed');
  if (Number.isFinite(t.inference_ms)) notes.push(t.inference_ms+' ms inference');
  if (Number.isFinite(t.sensing_ms)) notes.push(t.sensing_ms+' ms sensing');
  if (typeof t.mounted==='boolean') notes.push(t.mounted?'Disk mounted':'Off dock');
  if (Number.isFinite(t.duration_ms)) notes.push(t.duration_ms+' ms turtle call');
  put('confidence',notes.join(' · '));
  for (const update of tracks) update(current);
  const list=$('commands');
  [...list.children].forEach((b,i)=>pressed(b,current===i));
  const b=list.children[current];
  if (list.scrollHeight>list.clientHeight) {
    const dy=b.getBoundingClientRect().top-list.getBoundingClientRect().top;
    if (dy<0||dy+b.offsetHeight>list.clientHeight) list.scrollTop+=dy-30;
  }
  for (const b of $('jumps').children) pressed(b,current===+b.dataset.index);
  const stats=[['Position XYZ',o.pos],['Heading',o.facing],['Fuel',o.fuel],['Selected slot',o.slot],['Below',o.floor],['Last action',o.previous]];
  if (o.fuel_chest) {
    const [x,y,z]=o.fuel_chest;
    stats.push(['Chest offset',o.fuel_chest],['Fuel margin',o.fuel-Math.abs(x)-Math.abs(z)]);
    const heading={north:[0,-1],south:[0,1],east:[1,0],west:[-1,0]}[o.facing];
    if (heading) {
      const distances=(o.blocks||[]).filter(([a,b,c,n])=>b===0&&['bedrock','minecraft:bedrock'].includes(n)&&a*heading[1]===c*heading[0])
        .map(([a,b,c])=>a*heading[0]+c*heading[1]).filter(d=>d>0&&d<=24);
      if (distances.length) stats.push(['Moves left',Math.min(...distances)-1]);
    }
  }
  $('stats').replaceChildren(...stats.map(([k,v])=>{const d=el('div'); d.append(el('small',k),el('b',fmt(v)));return d}));
  const v=isLive?(run.variant||'adapter'):variant, sensor=isOnboard||isFollow||['adapter','no_goal','range'].includes(v);
  put('promptTitle',sensor?'Goal input':'Text request');
  put('request',['no_goal','blank'].includes(v)?'Goal embedding zeroed':t.request??(sensor&&goal?goal:'No request recorded'));
  let note=sensor?'The adapter uses features derived from the observation.':'The text request is built from the observation.';
  if (t.truncated) note+=' The encoded request was truncated.';
  if (isOnboard) note+=' Lua uses the cached goal vector, fresh turtle readings and the onboard scanner. The full step record includes any logged features and scores.';
  else if (isLive) note+=' CC sensor data is supplemented with GameTest state and the fixture’s chest location when present.';
  note+=' Block and loose item offsets are relative to the turtle in X, Y, Z order.';
  put('modelNote',note);
  table(o);
  put('raw',JSON.stringify(o,null,2).replace(/\[\s+([^\[\]{}]+?)\s+\]/g,(_,v)=>'['+v.replace(/,\s+/g,', ')+']'));
  put('full',pretty(t));
}
for (const id of ['onboard','sim','range','live','follow']) $(id).onclick=()=>{source(id);draw()};
$('compareLink').onclick=()=>{source('follow');draw()};
$('cohort').onchange=e=>{chooseComparison(e.target.value,variant);draw()};
$('case').onchange=e=>{if(isOnboard) onboardID=+e.target.value;else if (isLive) liveID=+e.target.value; else selected=filtered()[+e.target.value];draw()};
$('family').onchange=e=>{family=e.target.value;draw()};
$('variant').onchange=e=>{variant=e.target.value;draw()};
$('split').onchange=draw;
$('prev').onclick=()=>seek(current-1);
$('next').onclick=()=>seek(current+1);
$('step').oninput=e=>seek(+e.target.value-1);
$('export').onclick=()=>{
  const record=isLive?run:isRange?extra[diagnostics.indexOf(selected)]:isFollow?{cohort,...selected}:{id:selected.id,family,fixture,variant,...run};
  const link=el('a');
  link.href=URL.createObjectURL(new Blob([pretty(record)],{type:'application/json'}));
  link.download=isRange?selected.id+'-both.json':isFollow?cohort+'-'+selected.id+'-models.json':record.id+'-'+(isLive?mode:variant)+'.json';
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),30000);
};
source(onboard.length?'onboard':live.length?'live':'sim');
draw();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=RESULTS / "summary.json")
    parser.add_argument("--output", type=Path, default=RESULTS / "view.html")
    args = parser.parse_args()
    build(args.input, args.output)
