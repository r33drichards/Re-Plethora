"""Predict an entire JSON response in parallel from V4's penultimate hidden state.

No action classifier, grammar mask, forced prefix or post-processing. Each of 15
positions independently selects from the same learned vocabulary. The first
predicted EOS ends the string, which can be malformed.
"""
from hashlib import sha256
import json

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from .json_policy import detokenize, INPUT_LIMIT
from .primitive import parse_call, prompt
from .tact_engine import EOS
from .training_data.examples import examples
from .unified import features, Policy as DecisionPolicy, WEIGHTS

MODEL = WEIGHTS.with_name("json_sft.npz")
CORPUS = WEIGHTS.parent.parent / "training_data/v4.jsonl"
SEED = 1703
EPOCHS = 24


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


class Encoder:
    """Reuse the frozen V4 encoder and the two hidden layers. Discard its classifier."""
    def __init__(self):
        self.base = DecisionPolicy()
        self.base.head = self.base.head[:-1]

    @torch.no_grad()
    def hidden(self, goals, bits):
        states = np.concatenate([self.base.encode(goals), np.asarray(bits, np.float32)], axis=1)
        return self.base.head(torch.from_numpy(states))


def train():
    torch.set_num_threads(1)
    torch.manual_seed(SEED)
    torch.use_deterministic_algorithms(True)
    encoder = Encoder()
    engine = encoder.base.engine
    tokenizer = engine.tokenizer
    # Only training uses the label -> target string mapping.
    seqs = {a: (*tokenizer.encode(text), EOS) for a, text in engine.calls.items()}
    width = max(map(len, seqs.values()))
    vocab = sorted(set(i for seq in seqs.values() for i in seq))
    labels = {a: [vocab.index(i) for i in seq] + [-100]*(width-len(seq)) for a, seq in seqs.items()}
    goals, bits, targets = [], [], []
    prev_obs = None
    for goal, obs, action in examples("v4"):
        if obs is not prev_obs:
            current = features(obs)
        prev_obs = obs
        goals.append(goal)
        bits.append(current)
        targets.append(labels[action])
    print(len(goals), "training pairs", width, "positions", len(vocab), "tokens", flush=True)
    # Use the same normalized goal cache construction as V4 training.
    encoder.base.encode(sorted(set(goals)))
    x = encoder.hidden(goals, bits)
    y = torch.tensor(targets)
    readout = nn.Linear(x.shape[1], width * len(vocab))
    optimizer = torch.optim.AdamW(readout.parameters(), lr=.008, weight_decay=.002)
    history = []
    for epoch in range(EPOCHS):
        correct = 0
        for index in torch.randperm(len(x)).split(512):
            prediction = readout(x[index]).view(-1, width, len(vocab))
            expected = y[index]
            loss = F.cross_entropy(prediction.flatten(0, 1), expected.flatten())
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()
            with torch.no_grad():
                correct += int(((prediction.argmax(2) == expected) | (expected == -100)).all(1).sum())
        history.append(dict(epoch=epoch+1, exact_before_updates=correct))
        print(history[-1], flush=True)
    with torch.no_grad():
        correct = sum(int(((readout(batch).view(-1, width, len(vocab)).argmax(2) == target)
                           | (target == -100)).all(1).sum())
                      for batch, target in zip(x.split(1024), y.split(1024), strict=True))
    np.savez_compressed(MODEL, vocab=vocab, positions=width, weight=readout.weight.detach().numpy(),
                        bias=readout.bias.detach().numpy())
    record = dict(seed=SEED, epochs=EPOCHS, device="cpu", torch=torch.__version__, history=history,
                  frozen="V4 goal encoder and first two linear layers with ReLU",
                  trainable=sum(p.numel() for p in readout.parameters()), positions=width,
                  tokens=vocab, pieces=[tokenizer.pieces[i] for i in vocab],
                  train_exact=correct, examples=len(y),
                  sha256={p.name: digest(p) for p in (WEIGHTS, CORPUS, MODEL)})
    MODEL.with_suffix(".json").write_text(json.dumps(record, indent=2)+"\n")
    print("Exact training sequences", correct, "/", len(y), flush=True)


class Policy:
    def __init__(self):
        meta = json.loads(MODEL.with_suffix(".json").read_text())
        for path in (MODEL, WEIGHTS):
            if meta["sha256"][path.name] != digest(path):
                raise ValueError(f"Unexpected checkpoint: {path.name}")
        self.encoder = Encoder()
        self.engine = self.encoder.base.engine
        with np.load(MODEL, allow_pickle=False) as data:
            self.vocab = torch.tensor(data["vocab"])
            self.width = int(data["positions"])
            self.w = torch.tensor(data["weight"])
            self.b = torch.tensor(data["bias"])

    @torch.inference_mode()
    def generate(self, goal, obs):
        tokenizer = self.engine.tokenizer
        ids = tokenizer.request(goal)
        bits = [int(i) for i in features(obs)]
        h = self.encoder.hidden([goal], [bits])
        scores = F.linear(h, self.w, self.b).view(self.width, -1)
        prediction = self.vocab[scores.argmax(1)].tolist()
        eos = EOS in prediction
        output = prediction[:prediction.index(EOS)] if eos else prediction
        raw = detokenize(tokenizer.pieces, output)
        action = error = None
        try:
            action = parse_call(raw)
        except ValueError as exc:
            error = str(exc)
        # Render the common audit string only after prediction. The network saw
        # the bare wrapped goal and features, never this diagnostic request.
        return dict(request=prompt(goal, obs), raw=raw, error=error, action=action, features=bits,
                    input_ids=list(ids[:INPUT_LIMIT]), output_ids=output,
                    truncated=len(ids) > INPUT_LIMIT, eos=eos)


if __name__ == "__main__":
    train()
