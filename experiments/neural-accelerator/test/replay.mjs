// Replay the live turtle's sensor prompts with the pinned upstream JS engine.
import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { isDeepStrictEqual } from "node:util";
import { Model, concat } from "../upstream/TACT/docs/engine/tact.js";
import { Tokenizer } from "../upstream/TACT/docs/engine/tokenizer.js";
import { requestText } from "../upstream/TACT/docs/engine/text.js";

const root = resolve(process.argv[2] ?? "evidence");
const rows = readFileSync(resolve(root, "harvest.log"), "utf8").trim().split(/\r?\n/).map(s => JSON.parse(s));
const load = name => readFileSync(new URL("../upstream/TACT/docs/model/" + name, import.meta.url));
const model = new Model(Uint8Array.from(load("tact.safetensors")).buffer, JSON.parse(load("config.json")));
const tokenizer = new Tokenizer(JSON.parse(load("tokenizer.json")));
const bound = rows.find(r => r.event === "bound");
const schemaIds = tokenizer.encode(bound.schema).slice(1, 1345);
const tools = model.encode(schemaIds);
const replays = rows.filter(r => r.event === "prediction").map(r => {
  const input = tokenizer.encode(requestText(r.request)).slice(0, 256);
  const output = model.generate(concat(model.encode(input), tools), 96);
  const text = tokenizer.decode(output);
  const exact = isDeepStrictEqual(input, r.input_ids) &&
    isDeepStrictEqual(output, r.output_ids) && text === r.raw;
  return { request: r.request, acceptedByTurtle: r.accepted, input, output, text, exact };
});
const pass = schemaIds.length === bound.schema_tokens && replays.some(r => r.acceptedByTurtle)
  && replays.every(r => r.exact);
mkdirSync(resolve(root, "audit"), { recursive: true });
writeFileSync(resolve(root, "audit/harvest-replay.json"),
  JSON.stringify({pass, schema: bound.schema, schemaIds, replays}, null, 2) + "\n");
console.log("TACT harvest replay", pass ? "PASS" : "FAIL", replays.length, "predictions");
if (!pass) process.exitCode = 1;
