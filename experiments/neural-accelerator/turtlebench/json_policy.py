"""Frozen upstream TACT. Greedy full-vocabulary generation, no forced JSON or repair."""
import math
import torch
from torch.nn import functional as F

from .primitive import SCHEMA, parse_call, prompt
from .tact_engine import BOS, EOS, TactEngine
from .world import ACTIONS

INPUT_LIMIT = 256
OUTPUT_LIMIT = 96


def detokenize(pieces, ids):
    # Same byte fallback and initial space handling as the CC floppy.
    data = b"".join(bytes([i - 8]) if 8 <= i < 264 else pieces[i].encode("utf8")
                    for i in ids if i >= 4)
    return data.decode("utf8", errors="replace").replace("▁", " ").removeprefix(" ")


class JsonPolicy:
    def __init__(self):
        self.engine = TactEngine(ACTIONS)
        if self.engine.schema != SCHEMA:
            raise ValueError("Decoder and verifier disagree on the tool schema")

    def _tokens(self, cache):
        # One KV history for each of TACT's four iterations of its shared block.
        # At position t only the newest token can affect the next logits.
        model = self.engine.model
        dec = model.dec
        block = dec.block
        sa, ca = block.self_attn, block.cross_attn
        keys, values, mask = cache
        d = model.cfg.d // sa.h
        angles = torch.arange(OUTPUT_LIMIT)[:, None] * torch.exp(
            -math.log(10000.0) * torch.arange(0, d, 2) / d)
        cos, sin = angles.cos(), angles.sin()
        history = torch.empty(len(dec.norms), 2, 1, sa.h, OUTPUT_LIMIT, d)
        token = BOS
        for t in range(OUTPUT_LIMIT):
            def rotary(x):
                a, b = x[..., ::2], x[..., 1::2]
                return torch.stack((a*cos[t] - b*sin[t], a*sin[t] + b*cos[t]), -1).flatten(-2)

            x = model.emb[token].view(1, 1, -1)
            for i, norms in enumerate(dec.norms):
                h = norms[0](x)
                q = rotary(sa.q(h).view(1, sa.h, 1, d))
                k, v = history[i, :, :, :, :t+1, :]
                k[:, :, -1] = rotary(sa.k(h).view(1, sa.h, d))
                v[:, :, -1] = sa.v(h).view(1, sa.h, d)
                y = F.scaled_dot_product_attention(q, k, v)
                x = x + sa.o(y.reshape(1, 1, -1))
                q = ca.q(norms[1](x)).view(1, ca.h, 1, -1)
                y = F.scaled_dot_product_attention(q, keys, values, attn_mask=mask)
                x = x + ca.o(y.reshape(1, 1, -1))
                x = x + block.ffn[1](F.relu(block.ffn[0](norms[2](x))))
            token = int((dec.final(x) @ model.emb.T).argmax())
            yield token
            if token == EOS:
                return

    @torch.inference_mode()
    def generate(self, goal, obs):
        engine = self.engine
        request = prompt(goal, obs)
        ids = engine.tokenizer.request(request)
        inputs = ids[:INPUT_LIMIT]
        cache = engine._cross_cache(*engine._memory([inputs]))
        output = []
        for token in self._tokens(cache):
            if token == EOS:
                break
            output.append(token)
        raw = detokenize(engine.tokenizer.pieces, output)
        action = error = None
        try:
            action = parse_call(raw)
        except ValueError as exc:
            error = str(exc)
        return dict(request=request, raw=raw, error=error, action=action,
                    input_ids=list(inputs), output_ids=output,
                    truncated=len(inputs) < len(ids), eos=token == EOS)
