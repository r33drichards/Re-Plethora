// Offline single-example memorization test. Run from project root on Node 24:
// node test/tune-demo.mjs [path/to/commands.jsonl]
// Writes only evidence/tuning/. No model checkpoints are modified or installed.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, readFileSync, mkdirSync, writeFileSync } from "node:fs";
import { Model, concat } from "../upstream/TACT/docs/engine/tact.js";
import { Tokenizer } from "../upstream/TACT/docs/engine/tokenizer.js";
import { requestText } from "../upstream/TACT/docs/engine/text.js";

const hash = bytes => createHash("sha256").update(bytes).digest("hex");
const load = name => readFileSync(new URL("../upstream/TACT/docs/" + name, import.meta.url));
const records = readFileSync("evidence/primitive/primitive.log");
const replay = JSON.parse(readFileSync("evidence/primitive/audit/primitive-replay.json"));
assert.ok(replay.pass);
assert.equal(hash(records), replay.logSHA256);
for (const [name, digest] of Object.entries(replay.files)) assert.equal(hash(load(name)), digest);
const rows = records.toString().trim().split(/\r?\n/).map(line => JSON.parse(line));
const first = rows.find(r => r.event === "prediction");
const bound = rows.find(r => r.event === "bound");
const commands = process.argv[2] || ["evidence/traced/commands.jsonl", "evidence/trace/commands.jsonl",
  "traced/world/computercraft/computer/42/commands.jsonl"].find(path => existsSync(path));
const labelRow = JSON.parse(readFileSync(commands, "utf8").split(/\r?\n/, 1)[0]);
assert.equal(labelRow.seq, 1);
assert.equal(labelRow.command, "forward");
assert.equal(labelRow.ok, true);
assert.deepEqual(labelRow.args, []);
const target = JSON.stringify([{name:labelRow.command, arguments:{}}]);
const tokenizer = new Tokenizer(JSON.parse(load("model/tokenizer.json")));
const targetIds = tokenizer.encode(target);
assert.equal(tokenizer.decode(targetIds), target);
const EOS = 3;
const labels = [...targetIds, EOS];
const requestIds = tokenizer.encode(requestText(first.request)).slice(0,256);
const toolIds = tokenizer.encode(bound.schema).slice(1,1345);
assert.deepEqual(requestIds, first.input_ids);
assert.deepEqual(toolIds, bound.schema_ids);
const cfg = JSON.parse(load("model/config.json"));
const { d, vocab } = cfg;
const model = new Model(Uint8Array.from(load("model/tact.safetensors")).buffer, cfg);
const original = model.dec.final.slice();
const memory = concat(model.encode(requestIds), model.encode(toolIds));
function greedy() {
  const ids = model.generate(memory, 96);
  return { ids, text:tokenizer.decode(ids), matchesTarget:tokenizer.decode(ids) === target };
}
const before = greedy();
assert.deepEqual(before.ids, first.output_ids);
assert.equal(before.text, first.raw);
console.log("Frozen model reproduces turtle. Target with EOS:", labels);

// Teacher forcing only: use the pinned generate loop in memory and replace
// its final RMSNorm/output projection + argmax with a callback. This captures
// x at each position and supplies the correct next input, starting from BOS.
// Both free-running tests above/below use the original imported Model.generate.
const source = load("engine/tact.js").toString();
const begin = source.indexOf("      const y = norm(D.final, x, 1, d);");
const end = source.indexOf("      tok = best;", begin);
assert.ok(begin > 0 && end > begin);
const teacherCode = source.slice(0,begin) + "      tok = onToken(x, t);" +
  source.slice(end + "      tok = best;".length);
const teacher = await import("data:text/javascript;base64," + Buffer.from(teacherCode).toString("base64"));
const frozen = [];
teacher.Model.prototype.generate.call(model, memory, labels.length-1, (x,t) => {
  const invRMS = 1 / Math.sqrt(x.reduce((s,a) => s+a*a,0)/d + 1e-6);
  frozen.push({x, invRMS});
  return labels[t];
});
assert.equal(frozen.length, labels.length);

// Exact full-vocabulary mean cross-entropy in nats. Differentiate the smooth
// affine layer through float32 rounding, and round each proposed gain to fp16.
// Logits use the same float32 activations and f64 reductions as upstream JS.
function evaluate(g) {
  const y = new Float32Array(d), logits = new Float64Array(vocab);
  const grad = new Float64Array(d), dy = new Float64Array(d);
  let loss = 0;
  const predicted = [];
  for (let i=0; i<labels.length; i++) {
    const {x,invRMS} = frozen[i], truth = labels[i];
    for (let j=0;j<d;j++) y[j]=g[j]*x[j]*invRMS;
    let top = -Infinity, best = 0;
    for (let v=0;v<vocab;v++) {
      let z=0;
      for (let j=0,k=v*d;j<d;j++) z+=y[j]*model.emb[k+j];
      logits[v]=z;
      if (z>top) {top=z;best=v}
    }
    predicted.push(best);
    const diff = top-logits[truth];
    let sum=0;
    for (let v=0;v<vocab;v++) sum+=(logits[v]=Math.exp(logits[v]-top));
    loss+=diff+Math.log(sum);
    dy.fill(0);
    for (let v=0;v<vocab;v++) {
      const residual=logits[v]/sum-(v===truth?1:0);
      for (let j=0,k=v*d;j<d;j++) dy[j]+=residual*model.emb[k+j];
    }
    for (let j=0;j<d;j++) grad[j]+=dy[j]*x[j]*invRMS/labels.length;
  }
  return {loss:loss/labels.length, grad, predicted};
}
const history = [];
let g=original.slice(), current=evaluate(g);
function record(rate) {
  const {loss,predicted}=current;
  const fit=predicted.every((p,i)=>p===labels[i]);
  history.push({step:history.length,rate,loss,predicted,fit});
  console.log("Step", history.length-1, "training CE", loss, "teacher-forced sequence fit",fit);
  return fit;
}
record(0);
for (let step=1;step<=24;step++) {
  const {loss,grad}=current;
  const sq=grad.reduce((s,a)=>s+a*a,0);
  if (!(sq>0)) break;
  // Polyak step with zero lower bound and backtracking for strict decrease.
  let rate=1.35*loss/sq, improved=false;
  for (let trial=0;trial<8;trial++,rate/=2) {
    const candidate=Float32Array.from(g,(v,j)=>Math.f16round(v-rate*grad[j]));
    const next=evaluate(candidate);
    if (next.loss<loss) {
      g=candidate;current=next;improved=true;break;
    }
  }
  if (!improved || (record(rate) && current.loss<0.02)) break;
}
assert.ok(current.loss<history[0].loss);
model.dec.final=g;
const after=greedy();
model.dec.final=original;
assert.equal(hash(load("model/tact.safetensors")),replay.files["model/tact.safetensors"]);
const delta=Array.from(g,(value,j)=>value-original[j]);
const metrics={
  scope:"Offline one-example memorization. Training and evaluation use the same single context. No held-out or in-game evaluation of adapted gains. No generalization claim.",
  revision:replay.revision, originalWeightsSHA256:replay.files["model/tact.safetensors"],
  contextSHA256:hash(records), request:first.request, requestIds, schema:bound.schema, toolIds,
  labelSource:"First successful command in a separate scripted turtle trace, applied to the first primitive context",
  labelRow, target, targetIdsIncludingEOS:labels,
  parameter:"dec.final.g", trainable:d, examples:1, fp16Rounded:true,
  objective:"Mean full-vocabulary teacher-forced token cross-entropy, nats, including EOS",
  optimizer:"Gradient descent, 1.35 times loss over squared gradient norm, with step halving. Straight-through rounding. Up to 24 updates.",
  before:{...before,loss:history[0].loss}, after:{...after,loss:current.loss},
  updates:history.length-1, history,
  deltaL2:Math.hypot(...delta), maxAbsoluteDelta:Math.max(...delta.map(Math.abs)),
  deltaFile:"gain-delta.json"
};
mkdirSync("evidence/tuning",{recursive:true});
const write=(name,object)=>writeFileSync("evidence/tuning/"+name, JSON.stringify(object,null,2)+"\n");
write("gain-delta.json",{parameter:"dec.final.g", operation:"Add per index to the original 512 gains",delta});
write("metrics.json",metrics);
console.log("Before:",before.text,"\nAfter:",after.text,"\nSame-example exact match:",after.matchesTarget);
