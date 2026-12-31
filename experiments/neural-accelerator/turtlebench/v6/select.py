"""Choose on development groups and old-lesson paraphrases. No benchmark API."""
import argparse
from collections import Counter
import json

import numpy as np
import torch

from ..unified import Policy, WEIGHTS
from ..world import ACTIONS
from .demos import CACHE, HERE, digest, read, simulator, target
from .policy import Controller, NSENS, combine, distance, features, state_dict
from .train import ARMS, SEEDS, BATCH, EPOCHS, UPDATES, LR, cache, development

CENTERS = (1.5,3.5,5.5,8.5)


class Development:
    def __init__(self):
        self.meta = cache()
        self.prior = Policy()
        self.rows = list(development(self.meta))
        self.targets = [target(f,family,p) for _,f,family,_,p in self.rows]
        with np.load(CACHE/"table.npz") as d:
            self.support = torch.from_numpy(d["support"].astype(np.float32))
            self.novel = d["novel"]
            ids = {g:i for i,g in enumerate(d["names"])}
            requests = [ids[g] for _,_,_,g,_ in self.rows]
            self.tact = torch.from_numpy(d["tact"][requests])
            self.lex = torch.from_numpy(d["lexical"][requests])

    @torch.inference_mode()
    def evaluate(self, arm, net, center):
        """Step only predictions. Target states are consulted for grading after the fact."""
        full,lexical = ARMS.get(arm,(0,0,0,0))[2:]
        text = self.lex if lexical else self.tact
        worlds = [simulator(f,family) for _,f,family,_,_ in self.rows]
        seen = [set() for _ in worlds]
        active = list(range(len(worlds)))
        status = np.full(len(worlds),"budget",dtype=object)
        for _ in range(64):
            if not active:
                break
            states = [features(worlds[i].observe()) for i in active]
            sensor = torch.tensor(states,dtype=torch.float32)
            prior = self.prior.head(torch.cat((self.tact[active],sensor[:,:197]),1))
            if net is None:
                score = prior
            else:
                if not full:
                    sensor[:,197:]=0
                learned = net(torch.cat((text[active],sensor),1))[0]
                score = combine(prior,learned,distance(sensor,self.support),center)
            carry = []
            for i,bits,a in zip(active,states,score.argmax(1).tolist()):
                token = bytes(bits if full else bits[:197])
                if token in seen[i]:
                    status[i]="cycle"
                    continue
                seen[i].add(token)
                w = worlds[i]
                try:
                    ok = w.step(ACTIONS[a])
                except (ValueError,AssertionError):
                    ok = False
                if not ok:
                    status[i]="invalid"
                elif w.stopped:
                    status[i]="pass" if w.state()==self.targets[i].state() else "wrong_stop"
                else:
                    carry.append(i)
            active = carry
        for i,w in enumerate(worlds):
            if Counter(w.edits) - Counter(self.targets[i].edits):
                status[i]="wrong_edit"
        n = len(self.novel)
        passed = status=="pass"
        group = Counter()
        for (site,*_), ok in zip(self.rows[:n],passed[:n]):
            group[site] += int(ok)
        return dict(midpoint=center,development=int(passed[:n].sum()),
                    unseen=int(passed[:n][self.novel].sum()),retained=int(passed[n:].sum()),
                    sites_multiple=sum(k>=2 for k in group.values()),
                    status=Counter(status[:n]),n=n,n_unseen=int(self.novel.sum()),n_old=len(status)-n)


def load_model(arm,seed,meta):
    path = CACHE/f"{arm}-{seed}.npz"
    info = read(path.with_suffix(".json"))
    assert info["arm"]==arm and info["seed"]==seed
    assert info["sha256"]==digest(path) and info["source"]==digest(HERE/"train.py")
    assert info["table"]==meta["table.npz"] and len(info["history"])==EPOCHS
    net = Controller()
    with np.load(path) as arrays:
        net.load_state_dict(state_dict(net,arrays,""))
    return net.eval(),info


def screen(seed,controls):
    dev = Development()
    for arm in (list(ARMS)[:-1] if controls else ['full']):
        if seed==SEEDS[0] and arm=="full":
            prior = dev.evaluate("v4",None,None)
            (CACHE/"prior.json").write_text(json.dumps(prior)+"\n")
            print("prior",prior,flush=True)
        net, info = load_model(arm,seed,dev.meta)
        results = []
        for c in CENTERS if arm=="full" else (3.5,):
            row = dev.evaluate(arm,net,c)
            print(arm,seed,c,row["development"],row["unseen"],row["retained"],flush=True)
            results.append(row)
        (CACHE/f"{arm}-{seed}-dev.json").write_text(json.dumps(dict(
            sha256=info["sha256"],results=results,source=digest(HERE/"select.py")))+"\n")


def choose(controls=False):
    dev = Development()
    prior = read(CACHE/"prior.json")
    scores, candidates = [],[]
    for arm in (list(ARMS) if controls else ['full']):
        for seed in SEEDS:
            net,info = load_model(arm,seed,dev.meta)
            stats = read(CACHE/f"{arm}-{seed}-dev.json")
            assert stats["sha256"] == info["sha256"] and stats["source"] == digest(HERE/"select.py")
            scores.append(dict(**info,closed_loop=stats["results"]))
            if arm!="full":
                continue
            for row in stats["results"]:
                ok = row["retained"] >= prior["retained"]-.02*prior["n_old"]
                avg = .5*(row["development"]/row["n"]+row["unseen"]/row["n_unseen"])
                candidates.append((ok,avg if ok else 0,row["retained"],-seed,-row["midpoint"]))
    if controls:
        return json.dumps(dict(screen=scores,baseline=prior),sort_keys=True,indent=2)+"\n"
    ok,_,_,seed,center = max(candidates)
    seed,center = -seed,-center
    net,info = load_model("full",seed,dev.meta)
    archive = dict(actions=ACTIONS,mean=dev.prior.mean,center=center,
                   support=np.packbits(dev.support.numpy().astype(np.uint8),axis=1))
    for key,model in (("net.",net),("prior.",dev.prior.head)):
        archive.update({key+k:v.numpy() for k,v in model.state_dict().items()})
    path = CACHE/"selected.npz"
    np.savez_compressed(path,**archive)
    report = dict(checkpoint_sha256=digest(path),training=dev.meta,seeds=SEEDS,epochs=EPOCHS,
                  batch=BATCH,updates=UPDATES,lr=LR,optimizer="AdamW with cosine annealing",
                  torch=str(torch.__version__),inputs=dict(tact=512,lexical=512,sensors=NSENS),
                  actions=ACTIONS,trainable=sum(v.numel() for v in net.parameters()),
                  frozen_head=sum(v.numel() for v in dev.prior.head.parameters()),runtime_mask=False,
                  prior_sha256=digest(WEIGHTS),support=int(dev.support.shape[0]),prior_dev=prior,
                  screen=scores,selected_seed=seed,midpoint=center,passed_retention_gate=ok,
                  protocol=digest(HERE/"PROTOCOL.md"),selection=digest(HERE/"select.py"))
    print("Selection",seed,center,ok,digest(path))
    return path, json.dumps(report,sort_keys=True,indent=2)+"\n"


def freeze(check):
    path,report = choose()
    import gzip
    artifacts = {"policy.npz":path.read_bytes(),"training.json":report.encode()}
    for name in ("interventions.jsonl","episodes.jsonl"):
        raw = CACHE/name
        assert digest(raw)==cache()[name]
        artifacts[name+".gz"]=gzip.compress(raw.read_bytes(),mtime=0)
    for name,blob in artifacts.items():
        dest = HERE/name
        if check or dest.exists():
            assert dest.read_bytes()==blob,name
        else:
            dest.write_bytes(blob)


if __name__=="__main__":
    torch.set_num_threads(1)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed",choices=SEEDS,type=int)
    parser.add_argument("--controls",action="store_true")
    parser.add_argument("--freeze",action="store_true")
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    if args.seed:
        screen(args.seed,args.controls)
    elif args.controls:
        result = choose(True)
        if args.check:
            assert (HERE/'controls.json').read_text()==result
        else:
            (HERE/'controls.json').write_text(result)
    if args.freeze or args.check:
        freeze(args.check)
