"""Frozen CPU TACT for next-action experiments. No network access or model downloads.

The unmodified upstream Python model encodes <q>\\n{request}\\n and the function
schema separately. Decode exactly one compact JSON call by masking the next
token to legal continuations of that prefix. Only shared prefixes require a
score. The common prefix is BOS followed by [{"name":" and features are the
512 frozen final RMSNorm outputs there. select2 denotes select(slot=2).
All legal calls are reachable, including those sharing their first BPE token.
The gain comparison reuses the same decoder states and changes only dec.final.g,
using the earlier one-example offline experiment. Neither score is a free-form
generation test. Run this file directly to regenerate engine-check.json.
"""
from __future__ import annotations

import hashlib
import heapq
import json
import os
from pathlib import Path
import re
import sys
import time
from functools import lru_cache

import numpy as np
import torch
from safetensors.torch import load_file
from torch.nn import functional as F

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "upstream/TACT"
MODEL = UPSTREAM / "docs/model"
DELTA = ROOT / "evidence/tuning/gain-delta.json"
REVISION = "194f93902d60180a5ff8990407bc165dcbac7a5b"
PINS = {
    MODEL / "tact.safetensors": "7c8503f2db49b1ef489e256bb0e50823e1a540a6ac0f1b8a9160b758ccb70897",
    MODEL / "tokenizer.json": "0944c7284dc5d1e6f9482f2171334ab3941e2241950f917d458c3449a6476249",
    MODEL / "config.json": "ef67ebc758c874ea1a0c242230482e101254b2db373b48590cb8626851c92d9d",
    UPSTREAM / "tact/model.py": "1c4066f14fc51989c900115061b4362dc1fff09a48f20f39b633ddcf0d264ed5",
    UPSTREAM / "tact/weights.py": "d2981359166e5165b4ec36fa67e81d1b8f19399d78720ae4afd646446250b068",
    UPSTREAM / "tact/text.py": "76a30f4d07ece40e6c98e15bf414b354e183b2650df4a7761dfdeafb45a0f5a0",
    DELTA: "df13a70339cbc21bbab639fafdb9b6936e1a919f683f36c27841541a2dd0c455",
}
for path, digest in PINS.items():
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Unexpected file hash for {path}")
sys.path.insert(0, str(UPSTREAM))
from tact.model import BOS, EOS, PAD, TACT, Config
from tact.text import functions_text, request_text
from tact.weights import from_file
sys.path.pop(0)


class BPE:
    """Same byte fallback, frozen symbols and leftmost merge order as tokenizer.js."""
    def __init__(self):
        self.pieces = json.loads((MODEL / "tokenizer.json").read_text())
        self.ids = {s: i for i, s in enumerate(self.pieces)}
        self.symbols = set(self.pieces[4:8])
        self.split = re.compile("|".join(map(re.escape, self.pieces[4:8])) + "|.", re.S)

    @lru_cache(maxsize=2048)
    def encode(self, text):
        if not text:
            return ()
        pieces = self.split.findall("▁" + text.replace(" ", "▁"))
        n = len(pieces)
        prev, nxt = list(range(-1, n-1)), list(range(1, n+1))
        heap = []

        def offer(i):
            if i < 0 or nxt[i] >= n:
                return
            j = nxt[i]
            if pieces[i] in self.symbols or pieces[j] in self.symbols:
                return
            rank = self.ids.get(pieces[i] + pieces[j])
            if rank is not None:
                heapq.heappush(heap, (rank, i, j))

        for i in range(n):
            offer(i)
        while heap:
            rank, i, j = heapq.heappop(heap)
            if nxt[i] != j or pieces[i] + pieces[j] != self.pieces[rank]:
                continue
            pieces[i] = self.pieces[rank]
            pieces[j] = ""
            nxt[i], nxt[j] = nxt[j], n
            if nxt[i] < n:
                prev[nxt[i]] = i
            offer(prev[i])
            offer(i)
        ids = []
        for p in pieces:
            if p in self.ids:
                ids.append(self.ids[p])
            elif p:
                ids.extend(8+b for b in p.encode("utf-8"))
        return tuple(ids)

    def request(self, text):
        return self.encode(request_text(text))

    def schema(self, text):
        ids = self.encode(text)
        if not ids or ids[0] != self.ids["▁"] or len(ids) > 1345:
            raise ValueError("Expected a <tools> schema of at most 1344 tokens")
        return ids[1:]


def _schema(actions):
    calls, functions = {}, {}
    for command in actions:
        if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]*", command):
            raise ValueError(f"Invalid atomic command {command!r}")
        match = re.fullmatch(r"select([1-9]|1[0-6])", command)
        name = "select" if match else command
        args = {"slot": int(match[1])} if match else {}
        tool = {"name": name}
        if match:
            tool["parameters"] = {"properties": {"slot": {"type": "integer"}}, "required": ["slot"]}
        if name in functions and functions[name] != tool:
            raise ValueError("Ambiguous select commands")
        functions[name] = tool
        calls[command] = json.dumps([{"name": name, "arguments": args}], separators=(",", ":"))
    return functions_text(list(functions.values())), calls


def _branch(prefix, leaves):
    # Collapse forced token runs. A leaf uniquely determines the remaining JSON.
    groups = {}
    for ids, action in leaves:
        groups.setdefault(ids[len(prefix)], []).append((ids, action))
    edges = {}
    for token, group in sorted(groups.items()):
        if len(group) == 1:
            edges[token] = group[0][1]
        else:
            common = tuple(os.path.commonprefix([ids for ids, _ in group]))
            edges[token] = _branch(common, group)
    return (BOS,) + prefix, edges


def _pad(rows):
    result = torch.full((len(rows), max(map(len, rows))), PAD, dtype=torch.long)
    for i, row in enumerate(rows):
        result[i, :len(row)] = torch.tensor(row)
    return result


def _batches(rows):
    order = sorted(range(len(rows)), key=lambda i: len(rows[i]))
    for start in range(0, len(rows), 16):
        yield order[start:start+16]


class TactEngine:
    @torch.inference_mode()
    def __init__(self, actions: list[str]):
        if not actions or len(set(actions)) != len(actions):
            raise ValueError("Provide distinct action strings")
        torch.set_num_threads(int(os.environ.get("TACT_THREADS", "2")))
        self.actions = list(actions)
        self.tokenizer = BPE()
        self.schema, self.calls = _schema(actions)
        self.schema_ids = self.tokenizer.schema(self.schema)
        self.prefix = self.tokenizer.encode('[{"name":"')
        leaves = [(self.tokenizer.encode(text) + (EOS,), key) for key, text in self.calls.items()]
        if any(ids[:len(self.prefix)] != self.prefix for ids, _ in leaves):
            raise ValueError("Tool names must have a shared JSON opening")
        self.root = _branch(self.prefix, leaves)
        self.model = TACT(Config(**json.loads((MODEL / "config.json").read_text())))
        shapes = {k: v.shape for k, v in self.model.state_dict().items()}
        self.model.load_state_dict(from_file(load_file(MODEL / "tact.safetensors"), shapes))
        self.model.eval()
        self.gain = self.model.dec.final.g + torch.tensor(json.loads(DELTA.read_text())["delta"])
        self.tools, self.tool_mask = self.model.encode(_pad([self.schema_ids]))

    def _memory(self, rows):
        x, keep = self.model.encode(_pad(rows))
        return (torch.cat([x, self.tools.expand(len(rows), -1, -1)], dim=1),
                torch.cat([keep, self.tool_mask.expand(len(rows), -1)], dim=1))

    def _cross_cache(self, memory, keep):
        # TACT shares one decoder block. Cross keys and values depend only on
        # the memory, so reuse them across all branches and decoder iterations.
        attn = self.model.dec.block.cross_attn
        def heads(t):
            return t.view(*t.shape[:2], attn.h, -1).transpose(1, 2)
        return heads(attn.k(memory)), heads(attn.v(memory)), keep[:, None, None, :]

    def _features(self, prefixes, cache):
        # Equivalent to TACT.decode through the last normalization. Keep the
        # pre-gain row so the alternate final gain can act on exactly the same x.
        dec = self.model.dec
        block = dec.block
        attn = block.cross_attn
        x = F.embedding(_pad(prefixes), self.model.emb)
        b, t, d = x.shape
        causal = torch.ones(t, t, dtype=torch.bool).tril()[None, None]
        keys, values, mask = cache
        for norms in dec.norms:
            h = norms[0](x)
            x = x + block.self_attn(h, h, causal, True)
            q = attn.q(norms[1](x)).view(b, t, attn.h, -1).transpose(1, 2)
            y = F.scaled_dot_product_attention(q, keys, values, attn_mask=mask)
            x = x + attn.o(y.transpose(1, 2).reshape(b, t, d))
            x = x + block.ffn[1](F.relu(block.ffn[0](norms[2](x))))
        x = x[torch.arange(b), [len(p)-1 for p in prefixes]]
        return dec.final(x), self.gain * x * torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + 1e-6)

    def _predict_batch(self, rows):
        cache = self._cross_cache(*self._memory(rows))
        result = [{} for _ in rows]
        pending = {(i, self.root[0]): (self.root, ["base", "gain"]) for i in range(len(rows))}
        first = True
        while pending:
            items = list(pending.items())
            pending = {}
            for begin in range(0, len(items), 16):
                batch = items[begin:begin+16]
                indices = [key[0] for key, _ in batch]
                prefixes = [key[1] for key, _ in batch]
                selected = cache if first else tuple(t[indices] for t in cache)
                base, gain = self._features(prefixes, selected)
                scores = {"base": base @ self.model.emb.T, "gain": gain @ self.model.emb.T}
                for j, ((i, _), (node, variants)) in enumerate(batch):
                    if first:
                        result[i]["features"] = base[j].tolist()
                    legal = list(node[1])
                    for variant in variants:
                        token = legal[int(scores[variant][j, legal].argmax())]
                        nxt = node[1][token]
                        if isinstance(nxt, str):
                            result[i][variant] = nxt
                        else:
                            pending.setdefault((i, nxt[0]), (nxt, []))[1].append(variant)
            first = False
        return result

    @torch.inference_mode()
    def predict(self, requests: list[str]) -> list[dict]:
        """Apply the upstream worker's 256-request-token cap. Preserve input order."""
        tokens = [self.tokenizer.request(r) for r in requests]
        out = [None] * len(tokens)
        for idx in _batches(tokens):
            batch = self._predict_batch([tokens[i][:256] for i in idx])
            for i, row in zip(idx, batch):
                out[i] = dict(row, tokens=min(len(tokens[i]), 256), truncated=len(tokens[i]) > 256)
        return out

    @torch.inference_mode()
    def goals(self, requests: list[str]) -> np.ndarray:
        """Masked mean of the 512-D final encoder rows for each bare instruction."""
        tokens = [self.tokenizer.request(r)[:256] for r in requests]
        out = np.empty((len(tokens), 512), dtype=np.float32)
        for idx in _batches(tokens):
            mem, keep = self.model.encode(_pad([tokens[i] for i in idx]))
            out[idx] = ((mem * keep.unsqueeze(-1)).sum(1) / keep.sum(1, keepdim=True)).numpy()
        return out


@torch.inference_mode()
def _check():
    """Compare prior CC tokens and check every branch against stock TACT.decode."""
    if __package__:
        from .world import ACTIONS
    else:
        from world import ACTIONS
    engine = TactEngine(ACTIONS)
    model, tok = engine.model, engine.tokenizer

    def trace(folder):
        path = ROOT / "evidence" / folder / "primitive.log"
        events = [json.loads(s) for s in path.read_text().splitlines()]
        bound = next(e for e in events if e["event"] == "bound")
        records = [e for e in events if e["event"] == "prediction"]
        assert list(tok.schema(bound["schema"])) == bound["schema_ids"]
        for e in records:
            assert list(tok.request(e["request"])) == e["input_ids"]
        return bound, records

    bound, records = trace("primitive")
    compact, short_records = trace("compact")
    first = records[0]
    request, tools = first["input_ids"], bound["schema_ids"]
    mem, keep = model.encode(_pad([request]))
    schema, valid = model.encode(_pad([tools]))
    memory, mask = torch.cat((mem, schema), 1), torch.cat((keep, valid), 1)
    # Unrestricted greedy reproduction with the exact historical schema. No
    # JSON trie or tuned weights. Every prefix sees only the prior output IDs.
    original = first["output_ids"]
    predictions = model.decode(_pad([[BOS] + original]), memory, mask)[0].argmax(-1).tolist()
    expected = original + [EOS]
    mismatch = next((i for i, pair in enumerate(zip(expected, predictions)) if pair[0] != pair[1]), None)
    check = dict(source="evidence/primitive/primitive.log", step=first["step"],
                 schema_tokens=len(tools), input_tokens=len(request),
                 method="Unrestricted argmax for each recorded prefix including final EOS, using stock TACT.decode",
                 expected_ids=expected, python_ids=predictions,
                 exact=predictions == expected, first_mismatch_zero_based=mismatch)

    # For the separate constrained action set, compare the cached branch
    # forward pass with the original uncached model, including select(slot).
    prefixes, edges = [], []
    def collect(node):
        prefixes.append(node[0])
        edges.append(list(node[1]))
        for child in node[1].values():
            if not isinstance(child, str):
                collect(child)
    collect(engine.root)
    m, k = engine._memory([request])
    cache = engine._cross_cache(m, k)
    features, alt = engine._features(prefixes, [a.expand(len(prefixes), -1, -1, -1) for a in cache])
    hidden = []
    handle = model.dec.final.register_forward_hook(lambda _m, _args, y: hidden.append(y))
    stock = model.decode(_pad(prefixes), m.expand(len(prefixes), -1, -1), k.expand(len(prefixes), -1))
    handle.remove()
    ix = torch.arange(len(prefixes)), [len(p)-1 for p in prefixes]
    base_logits = stock[ix]
    old = model.dec.final.g
    try:
        model.dec.final.g = engine.gain
        gain_logits = model.decode(_pad(prefixes), m.expand(len(prefixes), -1, -1),
                                   k.expand(len(prefixes), -1))[ix]
    finally:
        model.dec.final.g = old
    def compare(actual, reference):
        return dict(max_absolute_error=float((actual-reference).abs().max()),
                    legal_argmax_equal=all(int(a[legal].argmax()) == int(b[legal].argmax())
                                           for a, b, legal in zip(actual, reference, edges)))
    result = dict(
        revision=REVISION, torch=torch.__version__, threads=torch.get_num_threads(),
        sha256={str(p.relative_to(ROOT)): digest for p, digest in PINS.items()},
        scheme="Masked greedy decoding over a trie of single compact JSON calls. Only legal branch tokens compete.",
        actions=ACTIONS, completions=engine.calls, schema=engine.schema, schema_ids=engine.schema_ids,
        prefix_ids_with_bos=engine.root[0], branches=len(prefixes),
        historical_tokenizer_checks=dict(exact=True, schemas=2, requests=len(records)+len(short_records),
                                         sources=["evidence/primitive/primitive.log", "evidence/compact/primitive.log"]),
        historical_unmasked_frozen=check,
        check_against_uncached_torch_decoder=dict(
            feature_max_absolute_error=float((features-hidden[0][ix]).abs().max()),
            base=compare(features @ model.emb.T, base_logits),
            gain=compare(alt @ model.emb.T, gain_logits)))
    batch = [e["request"] for e in records + short_records]
    started = time.perf_counter()
    outputs = engine.predict(batch)
    result["batch_seconds"] = time.perf_counter()-started
    result["constrained_on_historical_requests_with_new_schema"] = [
        {key:value for key,value in row.items() if key != "features"} for row in outputs]
    goals = engine.goals(["Mine wood", "Stop"])
    assert goals.shape == (2, 512) and goals.dtype == np.float32 and np.isfinite(goals).all()
    assert all(r["base"] in ACTIONS and r["gain"] in ACTIONS and len(r["features"]) == 512 for r in outputs)
    assert engine.predict([]) == [] and engine.goals([]).shape == (0, 512)
    output = Path(__file__).with_name("engine-check.json")
    output.write_text(json.dumps(result, indent=2) + "\n")
    print("CC first-response match", check["exact"], "first divergence", mismatch)
    print("Branches", len(prefixes), result["check_against_uncached_torch_decoder"])
    print("Batched samples", result["batch_seconds"], result["constrained_on_historical_requests_with_new_schema"])


if __name__ == "__main__":
    _check()
