"""Joint supervised continuation of V3. No evaluation prompts or game logs are read."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F

from . import adapter
from .beacon.train import Practice, demonstrate, layout
from .unified import features, WEIGHTS
from .world import ACTIONS, World, HEADINGS

DATA = Path(__file__).parent / "training_data"
PARENT = WEIGHTS.with_name("calibrated.npz")
SEED = 1603
EPOCHS = 22
BUILD = [
    "Complete the three by three base to the front and right, then activate its central beacon. Park above the middle of the near edge facing back.",
    "Fill a square of nine mineral blocks from here, three ahead including this spot and three across to your right. Place the beacon on the center. End one above the beacon on the near side, facing away from it.",
    "Finish the platform and build the beacon. Use the blocks from slot one for the 3x3 floor and set the beacon from the next slot over the center. Move clear on the starting side.",
    "Construct a working beacon. Lay the remaining tiles of a 3 by 3 pad at this elevation going forward and right. Mount the beacon over its middle and leave its beam clear. Stop above the near edge looking outward.",
    "Raise a beacon on the middle of a square base three blocks wide. Fill missing tiles to the front and right. Hover above the central block on the near edge and face back.",
    "Build a beacon on a complete 3x3 mineral foundation, keeping any tiles already in place. Start at the near left corner. Use the beacon from slot two. Leave the center clear overhead and finish one step back, facing out.",
]
TURN = [
    "Turn left once, then stop. Leave the supplies alone.",
    "Stay in this spot and face a quarter turn to the left. Do not build anything.",
    "Rotate left by ninety degrees without moving or placing any blocks.",
    "Make a single left turn here and wait.",
    "Point left and stop immediately. Save the construction materials.",
    "Face left without beginning work on the platform.",
]


def corpus():
    for line in (DATA / "v3.jsonl").read_text().splitlines():
        yield json.loads(line)
    practice = [json.loads(line)["fixture"] for line in (DATA / "beacon.jsonl").read_text().splitlines()]
    for facing, material in [("west", "gold_block"), ("south", "emerald_block"), ("east", "diamond_block")]:
        practice.append(layout(HEADINGS.index(facing), material, []))
    for i, fixture in enumerate(practice):
        w = Practice(fixture)
        plan = []
        for action in demonstrate(w):
            if not w.step(action):
                raise ValueError(action)
            plan.append(action)
        # Pair exactly the same inventory and world with a conflicting language instruction.
        for family, goals, labels in (("beacon-build", BUILD, plan), ("turn-only", TURN, ["turnLeft", "stop"])):
            yield dict(id=f"v4-{family}-{i:03}", family=family, fixture=fixture, goals=goals, plan=labels)


def train(*, on_epoch=None, write=True):
    torch.set_num_threads(1)
    torch.manual_seed(SEED)
    torch.use_deterministic_algorithms(True)
    prior = adapter.Policy(weights=PARENT)
    rows = list(corpus())
    path = DATA / "v4.jsonl"
    corpus_text = "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows)
    if write:
        path.write_text(corpus_text)
    elif path.read_text() != corpus_text:
        raise ValueError("Published V4 corpus does not match the generator")
    prior.encode([goal for r in rows for goal in r["goals"]])
    x, y, original = [], [], []
    for r in rows:
        w = (Practice if r["family"] == "beacon-build" else World)(r["fixture"])
        for a in r["plan"]:
            state = np.asarray(features(w.observe()), np.float32)
            for g in r["goals"]:
                x.append(np.concatenate((prior.cache[g], state)))
                y.append(ACTIONS.index(a))
                original.append(r["family"] not in ("beacon-build", "turn-only"))
            if not w.step(a):
                raise ValueError((r["id"], a))
        if not w.stopped:
            raise ValueError(r["id"])
    x, y, old = torch.from_numpy(np.stack(x)), torch.tensor(y), torch.tensor(original)
    net = adapter.network(x.shape[1])
    with torch.no_grad():
        for (name, p), prior_p in zip(net.named_parameters(), prior.head.parameters(), strict=True):
            if name == "0.weight":
                p.zero_()
                p[:, :prior_p.shape[1]].copy_(prior_p)
            else:
                p.copy_(prior_p)
        anchor = prior.head(x[:, :658])
    optimizer = torch.optim.AdamW(net.parameters(), lr=0.0015, weight_decay=.002)
    history = []
    for epoch in range(EPOCHS):
        for idx in torch.randperm(len(x)).split(256):
            batch = x[idx]
            batch[:, :512] += torch.randn_like(batch[:, :512]) * .055
            optimizer.zero_grad(set_to_none=True)
            loss = F.cross_entropy(net(batch), y[idx])
            # Retain the earlier behavior on non-construction demonstrations.
            keep = idx[old[idx]]
            if len(keep):
                loss = loss + .025 * F.mse_loss(net(x[keep]), anchor[keep])
            loss.backward()
            optimizer.step()
        with torch.no_grad():
            matches = net(x).argmax(1) == y
            history.append(dict(epoch=epoch+1, original=int(matches[old].sum()), added=int(matches[~old].sum())))
            print(history[-1], flush=True)
            if on_epoch is not None:
                on_epoch(epoch + 1, net)
    if not write:
        return history
    np.savez_compressed(WEIGHTS, mean=prior.mean, actions=ACTIONS,
                        **{k: t.numpy() for k, t in net.state_dict().items()})
    report = dict(parent=PARENT.name, seed=SEED, device="cpu", torch=torch.__version__,
                  epochs=EPOCHS, selected_by="fixed epoch count", trajectories=len(rows),
                  families=Counter(r["family"] for r in rows), teacher_steps=sum(len(r["plan"]) for r in rows),
                  examples=len(y), original=int(old.sum()), added=int((~old).sum()), history=history,
                  features=197, parameters=sum(p.numel() for p in net.parameters()),
                  sha256={p.name: sha256(p.read_bytes()).hexdigest() for p in [PARENT, path, WEIGHTS]})
    WEIGHTS.with_suffix(".json").write_text(json.dumps(report, indent=2)+"\n")


if __name__ == "__main__":
    train()
