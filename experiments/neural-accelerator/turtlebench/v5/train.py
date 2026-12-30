"""Post-train the unchanged decision head. No evaluation inputs, logs or action filters."""

import json
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F

from ..unified import Policy, WEIGHTS
from ..world import ACTIONS
from .prepare import CACHE, HERE, META, SEED, digest, inputs, read

EPOCHS = 24
BATCH = 384
LR = 0.0010
NOISE = 0.06
INVALID = 0.8
ANCHOR = 0.008
FIRST_WEIGHT = 1.35
SELECTION = dict(unseen_path=.45, validation_path=.25, unseen_first=.10,
                 replay_path=.20, validation_invalid=-.10)


def load(name):
    with np.load(CACHE / (name+".npz"), allow_pickle=False) as d:
        data = {k: torch.from_numpy(d[k]) for k in ("x", "y", "allow", "starts", "unseen")}
    data["first"] = torch.zeros(len(data["y"]), dtype=torch.bool)
    data["first"][data["starts"]] = True
    labels = data["y"]
    assert data["allow"][torch.arange(len(labels)), labels].all()
    return data


def invalid_cost(scores, allowed):
    """Extra cost -log P(permitted actions). Each teacher action must be permitted."""
    return scores.logsumexp(1) - scores.masked_fill(~allowed, -torch.inf).logsumexp(1)


@torch.no_grad()
def assessment(net, data, thorough=False):
    # Exact agreement with an entire teacher trace is stricter than endpoint success.
    label, allowed = data["y"], data["allow"]
    pred = torch.cat([net(x).argmax(1) for x in data["x"].split(4096)])
    same = pred == label
    report = dict(action=float(same.double().mean()))
    if thorough:
        starts = data["starts"].numpy()
        matched = np.logical_and.reduceat(same.numpy(), starts)
        report.update(path=float(matched.mean()))
        if data["unseen"].any():
            unseen = data["unseen"].numpy()
            illegal = ~allowed[torch.arange(len(pred)), pred]
            report.update(unseen_path=float(matched[unseen].mean()),
                          unseen_first=float(same.numpy()[starts][unseen].mean()),
                          invalid=float(illegal.double().mean()),
                          first=float(same.numpy()[starts].mean()))
    return report


def evaluate(net, epoch, new, old, dev):
    net.eval()
    val = assessment(net, dev, True)
    anchor = assessment(net, old, True)
    row = dict(epoch=epoch, validation_action=val["action"], validation_path=val["path"],
               validation_first=val["first"], validation_invalid=val["invalid"],
               unseen_path=val["unseen_path"], unseen_first=val["unseen_first"],
               replay_action=anchor["action"], replay_path=anchor["path"],
               train_action=assessment(net,new)["action"])
    row["objective"] = sum(row[k]*v for k,v in SELECTION.items())
    print(epoch, {k:round(v,4) for k,v in row.items() if k!="epoch"}, flush=True)
    return row


def fit(check=False):
    if not __debug__:
        raise RuntimeError("Use assertions")
    torch.manual_seed(SEED)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    cache = read(CACHE/"tensors.json")
    assert cache["sources"] == inputs(), "Stale training data. Regenerate the inputs first."
    new, old, dev = (load(p) for p in ("train", "replay", "validation"))
    assert int(dev["unseen"].sum()) == read(META)["splits"]["validation"]["unseen_text"]
    policy = Policy()
    net = policy.head
    n = len(new["y"])
    rng = torch.Generator().manual_seed(SEED)
    opt = torch.optim.AdamW(net.parameters(), lr=LR, weight_decay=0.002)
    history = [evaluate(net, 0, new, old, dev)]
    samples, labels, allowed, first = [torch.cat([new[k], old[k]]) for k in ("x","y","allow","first")]
    with torch.no_grad():
        reference = torch.cat([net(x) for x in old["x"].split(4096)])
    best = -1.
    for epoch in range(1,EPOCHS+1):
        net.train()
        selected = torch.cat((torch.arange(n), n+torch.randperm(len(old["y"]), generator=rng)[:n]))
        for idx in selected[torch.randperm(2*n, generator=rng)].split(BATCH):
            batch = samples[idx]
            batch[:, :512] += torch.randn((len(batch),512), generator=rng)*NOISE
            scores = net(batch)
            loss = F.cross_entropy(scores, labels[idx], reduction="none")
            loss = loss + INVALID * invalid_cost(scores, allowed[idx])
            weight = 1 + (FIRST_WEIGHT-1)*(first[idx] & (idx<n)).float()
            loss = (weight*loss).mean()
            prior = idx[idx>=n] - n
            if len(prior):
                loss = loss + ANCHOR * F.mse_loss(net(old["x"][prior]),reference[prior])
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
        result = evaluate(net,epoch,new,old,dev)
        history.append(result)
        if result["objective"] > best:
            best = result["objective"]
            best_epoch = epoch
            weights = {k: v.detach().numpy().copy() for k,v in net.state_dict().items()}
    model = HERE/"policy.npz"
    archive = dict(mean=policy.mean,actions=ACTIONS,**weights)
    if check:
        with np.load(model, allow_pickle=False) as expected:
            for k, v in archive.items():
                assert np.array_equal(expected[k],v), k
    else:
        np.savez_compressed(model,**archive)
    report = dict(**cache, seed=SEED, parent_sha256=digest(WEIGHTS), checkpoint_sha256=digest(model),
                  source_sha256=digest(Path(__file__)), parameters=sum(p.numel() for p in net.parameters()),
                  inputs=dict(instruction=512, sensors=197), actions=ACTIONS, runtime_mask=False,
                  selected_epoch=best_epoch, history=history, selection_weights=SELECTION,
                  selection="Highest weighted development and replay score among epochs 1 through 24, earliest tie",
                  optimizer="AdamW", learning_rate=LR, weight_decay=.002, batch=BATCH,
                  torch=str(torch.__version__), goal_noise=NOISE, invalid_cost=INVALID,
                  v4_logit_anchor=ANCHOR, new_first_weight=FIRST_WEIGHT,
                  per_epoch=dict(new=n,replay=n),epochs=EPOCHS)
    manifest = HERE/"training.json"
    if check:
        assert report == read(manifest)
    else:
        manifest.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print("Selected", best_epoch, digest(model),flush=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    fit(parser.parse_args().check)
