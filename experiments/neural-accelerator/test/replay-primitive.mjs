// node test/replay-primitive.mjs [log directory] [audit directory]
// This checks numerical/model parity independently of task outcome or accepted actions.
import { createHash } from "node:crypto";
import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { isDeepStrictEqual } from "node:util";
import { Model, concat } from "../upstream/TACT/docs/engine/tact.js";
import { Tokenizer } from "../upstream/TACT/docs/engine/tokenizer.js";
import { requestText } from "../upstream/TACT/docs/engine/text.js";

const root = resolve(process.argv[2] ?? "evidence/primitive");
const audit = resolve(process.argv[3] ?? resolve(root, "audit"));
const log = readFileSync(resolve(root, "primitive.log"));
const rows = log.toString("utf8").trim().split(/\r?\n/).map(s => JSON.parse(s));
const bound = rows.find(e => e.event === "bound");
const finish = rows.at(-1);
if (!bound || finish?.event !== "finish") throw new Error("Expected a complete primitive.log with bound and finish events");

const revision = "194f93902d60180a5ff8990407bc165dcbac7a5b";
const files = {
  "engine/tact.js": "9376cde12f0c4370e694291f86a7e03464909e02a296cd2291a188b93d8e07a3",
  "engine/tokenizer.js": "992f29b02ef730cb41478b5eacf1e6664d2bf8862c2be12d037613cee9a26d68",
  "engine/text.js": "b504c9dfc7d82f28eb481d6627db021f2f34c2b63e2ac65ea457770b93a81470",
  "model/tokenizer.json": "0944c7284dc5d1e6f9482f2171334ab3941e2241950f917d458c3449a6476249",
  "model/tact.safetensors": "7c8503f2db49b1ef489e256bb0e50823e1a540a6ac0f1b8a9160b758ccb70897",
  "model/config.json": "ef67ebc758c874ea1a0c242230482e101254b2db373b48590cb8626851c92d9d"
};
const sha256 = buf => createHash("sha256").update(buf).digest("hex");
const pinned = {};
for (const [name, hash] of Object.entries(files)) {
  const bytes = readFileSync(new URL("../upstream/TACT/docs/" + name, import.meta.url));
  if (sha256(bytes) !== hash) throw new Error("Unexpected TACT file at " + name);
  pinned[name] = bytes;
}

const model = new Model(Uint8Array.from(pinned["model/tact.safetensors"]).buffer, JSON.parse(pinned["model/config.json"]));
const tokenizer = new Tokenizer(JSON.parse(pinned["model/tokenizer.json"]));
const schemaIds = tokenizer.encode(bound.schema).slice(1, 1345);
const schemaExact = isDeepStrictEqual(schemaIds, bound.schema_ids);
const tools = model.encode(schemaIds);

// Compare every request, including rejected output. All model input is
// independently tokenized from the literal schema and sensor prompt.
const replays = rows.filter(e => e.event === "prediction").map(r => {
  const input = tokenizer.encode(requestText(r.request)).slice(0, 256);
  const output = model.generate(concat(model.encode(input), tools), 96);
  const text = tokenizer.decode(output);
  // CC may serialize a zero-length array as {}.
  const recordedOutput = isDeepStrictEqual(r.output_ids, {}) ? [] : r.output_ids;
  const inputExact = isDeepStrictEqual(input, r.input_ids);
  const outputExact = isDeepStrictEqual(output, recordedOutput);
  const textExact = text === r.raw;
  const exact = inputExact && outputExact && textExact;
  console.log("step", r.step, "tokens", input.length, "in,", output.length, "out", exact ? "MATCH" : "MISMATCH");
  return { step:r.step, request:r.request, acceptedByTurtle:r.accepted, input, output, text,
    inputExact, outputExact, textExact, exact };
});
const pass = schemaExact && replays.length > 0 && replays.every(r => r.exact);
const report = {
  pass, scope:"Upstream JS token and text parity only",
  taskStatus:finish.status, taskReason:finish.reason, logSHA256:sha256(log),
  revision, files, schema:bound.schema, schemaIds, schemaExact, replays
};
mkdirSync(audit, { recursive:true });
writeFileSync(resolve(audit, "primitive-replay.json"), JSON.stringify(report,null,2) + "\n");
console.log("TACT primitive replay", pass ? "PASS" : "FAIL", schemaIds.length, "schema tokens,",
  replays.length, "predictions. Turtle task", finish.status);
if (!pass) process.exitCode = 1;
