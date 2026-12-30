// Run from the project root with Node 22+. Mirrors upstream docs/engine/worker.js.
// This is a new suite, not a transcription of the missing prototype's case file.
import { Model, concat } from "../upstream/TACT/docs/engine/tact.js";
import { Tokenizer } from "../upstream/TACT/docs/engine/tokenizer.js";
import { functionsText, requestText, parseCalls } from "../upstream/TACT/docs/engine/text.js";
import { readFileSync, writeFileSync } from "node:fs";
import { isDeepStrictEqual } from "node:util";
const load = name => readFileSync("upstream/TACT/docs/model/" + name);
const model = new Model(Uint8Array.from(load("tact.safetensors")).buffer, JSON.parse(load("config.json")));
const tokenizer = new Tokenizer(JSON.parse(load("tokenizer.json")));
const integer = {type:"integer"};
const direction = {enum:["forward","up","down"]};
const tool = (name, properties) => ({
  name, parameters:{type:"object", properties, required:Object.keys(properties)}
});
const schema = functionsText([
  tool("move", {direction:{enum:["forward","back","up","down"]},blocks:integer}),
  tool("turn", {direction:{enum:["left","right"]}}),
  ...["inspect","dig","place"].map(n => tool(n,{direction})),
  tool("select", {slot:integer}),
  tool("refuel", {count:integer})
]);
const call = (name, args) => ({name,arguments:args});
const move = (direction,blocks) => call("move",{direction,blocks});
const turn = direction => call("turn",{direction});
const cases = [
  ["turn left",turn("left")],
  ["move forward one block",move("forward",1)],
  ["turn left then move forward two blocks",turn("left"),move("forward",2)],
  ["inspect forward",call("inspect",{direction:"forward"})],
  ["dig forward",call("dig",{direction:"forward"})],
  ["place forward",call("place",{direction:"forward"})],
  ["refuel one item",call("refuel",{count:1})],
  ["select slot 12",call("select",{slot:12})],
  ["turn right",turn("right")],
  ["move up three blocks",move("up",3)],
  ["dig down",call("dig",{direction:"down"})],
  ["Advance five blocks",move("forward",5)]
];
const t = performance.now();
const schemaIds = tokenizer.encode(schema).slice(1,1345);
const functionMemory = model.encode(schemaIds);
const bind_ms = performance.now()-t;
console.log(schema, schemaIds.length, "schema tokens", bind_ms.toFixed(2), "ms");
writeFileSync("floppy/tools.lua", "return "+JSON.stringify(schema)+"\n");
const rows = cases.map(([request,...expected]) => {
  const start = performance.now();
  const ids = tokenizer.encode(requestText(request)).slice(0,256);
  const memory = concat(model.encode(ids), functionMemory);
  const before = performance.now();
  const out = model.generate(memory,256);
  const finish = performance.now();
  const text = tokenizer.decode(out);
  const correct = isDeepStrictEqual(parseCalls(text),expected);
  console.log(request, "=>", text, correct);
  return {request,ids,out,text,expected,correct,encode_ms:before-start,generate_ms:finish-before};
});
writeFileSync("test/results/upstream.json",JSON.stringify({schema,schemaIds,bind_ms,rows},null,2)+"\n");
// Include no scripted tool calls in the benchmark. A semantic result transfers
// only after the complete generated token sequence is verified on the turtle.
writeFileSync("floppy/test/cases.lua","return {schema={"+schemaIds.join(",")+"},\n"+
  rows.map(r => '  {request='+JSON.stringify(r.request)+',ids={'+r.ids.join(",")+'},out={'+r.out.join(",")+'},correct='+r.correct+'},').join("\n")+"\n}\n");
