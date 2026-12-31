"""Derive the training table. Never import jobs, evaluation logs or graders."""
import json
from collections import Counter

import numpy as np
import torch

from ..unified import Policy, WEIGHTS
from ..v5.prepare import inputs
from ..world import ACTIONS, compact
from .demos import CACHE, HERE, digest, paths, recovery, simulator, supervision, target, v5_predictions
from .isolate import exclusions, key
from .policy import words
from .rewrite import alternatives


def sources():
    return dict(**inputs(), v5=digest(HERE.parent/"v5/policy.npz"),
                **{n:digest(HERE/n) for n in ["demos.py","rewrite.py","policy.py","prepare.py","isolate.py",
                                               "sealed/manifest.json"]})


def build():
    torch.set_num_threads(1)
    assert __debug__
    CACHE.mkdir(exist_ok=True,parents=True)
    guards = exclusions()
    banned = set.union(*guards.values())
    seen = set()
    prior = Policy()
    starts, labels, preds = v5_predictions()
    data = {part:list(paths(part)) for part in ("train","replay","validation")}
    others = {}
    for site,_,_,_,plan,_ in data["train"]:
        others.setdefault(site,[]).append(plan)
    held = {key(g[0]) for _,_,_,g,_,_ in data["validation"]}
    retained = {family:sorted(alternatives(g[0],family))[-1] for _,_,family,g,_,_ in data["replay"]}
    holdouts = {key(g) for g in retained.values()}
    assert not holdouts & banned
    rows, interventions, episodes, log = [], [], [], []
    final, equal, divergent = 0,0,0
    counts, change, family_sizes = Counter(),Counter(),Counter()
    for part in ("train","replay"):
        for _, _, family, _, _, _ in data[part]:
            family_sizes[part,family] += 1
    for part in ("train","replay"):
        originals = {key(g) for *_,goals,plan,b in data[part] for g in goals}
        guards_for_text = banned|held|holdouts|originals
        for i, (site,f,family,goals,plan,branches) in enumerate(data[part]):
            replay = part=="replay"
            assert not any(key(g) in holdouts for g in goals)
            extra = alternatives(goals[0], family)
            if not extra:
                extra = ["Please help with this job. "+goals[0], goals[0]+" Thank you."]
            blocked = guards_for_text
            variants = [g for g in extra if key(g) not in blocked]
            seen.update(goals+variants)
            ep = len(episodes)
            episodes.append(dict(site=site,family=family,base=goals,rewrites=variants,part=part))
            t = target(f,family,plan)
            w = simulator(f,family)
            error = False
            weight = (60/family_sizes[part,family])**.29 * (6/len(plan))**.43
            if family=="fuel-return" and 0 <= f["fuel"] - plan.count("dig") <= 1:
                assert "refuel" not in plan
                change["enough_fuel_boundary"] += 1
                weight *= 2
            for j,a in enumerate(plan):
                rivals = branches.get(tuple(plan[:j]),set())
                if len(rivals)>1:
                    divergent += 1
                elif not replay and sum(p[:j+1]==plan[:j+1] for p in others[site]) > 1:
                    equal += 1
                sample = supervision(w,a,t,rivals)
                final += sample[3]
                risk = False
                if not replay:
                    k = starts[i]+j
                    assert labels[k] == sample[1]
                    if not error and preds[k] != labels[k]:
                        error = True
                        bad = ACTIONS[preds[k]]
                        correction = recovery(w,bad,goals[0],site,plan,j,t)
                        if correction:
                            row,event = correction
                            log.append(event)
                            interventions.append((*row, ep,weight,2.0))
                            counts[bad] += 1
                        elif bad in rivals and not sample[5][preds[k]]:
                            change["ambiguous_disagreement"] += 1
                        else:
                            risk = bad=="stop" or sample[3] or not sample[2][preds[k]] or (
                                6 <= preds[k] < 12 and not sample[4][preds[k]-6])
                            change["last_safe" if risk else "unresolved"] += 1
                emphasis = 1 + .5*(len(rivals)>1) + .6*risk
                rows.append((*sample,ep,weight,emphasis))
                assert w.step(a)
        print(part,len(rows),"decisions so far",flush=True)
    overlap = {n:len({key(g) for g in seen} & values) for n,values in guards.items()}
    assert not overlap["contrast"] and not overlap["sealed"]
    assert not {key(g) for g in seen} & holdouts
    train_keys = {key(h) for h in seen}
    novel = [key(g[0]) not in train_keys for _,_,_,g,_,_ in data["validation"]]
    summary = dict(sources=sources(),training_episodes=len(episodes),teacher_rows=len(rows),
                   recoveries=len(log),recovered_actions=counts,shared_next_rows=equal,
                   branches=divergent,complete_states=final,changes=change,prompt_intersections=overlap,
                   training_texts=len(seen),new_wordings=len(set(g for e in episodes for g in e["rewrites"])),
                   retention_probes=retained,validation_unseen=sum(novel))
    print("Recoveries",counts,"unseen",sum(novel),"overlap",overlap,flush=True)
    (CACHE/"interventions.jsonl").write_text("".join(compact(e)+"\n" for e in log))
    (CACHE/"episodes.jsonl").write_text("".join(compact(e)+"\n" for e in episodes))
    allwords = sorted(seen|set(retained.values())|{g[0] for _,_,_,g,_,_ in data["validation"]})
    ids = {g:i for i,g in enumerate(allwords)}
    for start in range(0,len(allwords),96):
        batch = allwords[start:start+96]
        assert max(len(prior.engine.tokenizer.request(g)) for g in batch)<=256
        prior.encode(batch)
        if start%960==0:
            print("Encoding",start,len(allwords),flush=True)
    x,y,ok,done,edits,wrong,todo,episode,weight,importance = zip(*(rows+interventions))
    old = np.array([episodes[k]["part"]=="replay" for k in episode])
    support = np.unique(np.array(x,dtype=np.uint8)[old,:197],axis=0)
    def indices(extended):
        # Two independent uniforms can select two equivalent views.
        table = []
        for e in episodes:
            gs = e["base"]+(e["rewrites"] if extended else [])
            table.append([ids[g] for g in gs]+[-1]*(12-len(gs)))
        return table
    np.savez(CACHE/"table.npz",x=np.asarray(x,np.float32),y=y,allowed=ok,done=done,edits=edits,
             wrong=wrong,todo=todo,episode=episode,weight=np.array(weight,np.float32),old=old,
             importance=np.array(importance,np.float32),support=support,novel=novel,
             names=allwords,base=indices(False),extended=indices(True),
             tact=np.stack([prior.cache[g] for g in allwords]),lexical=np.stack(list(map(words,allwords))))
    for artifact in ("episodes.jsonl","interventions.jsonl","table.npz"):
        summary[artifact] = digest(CACHE/artifact)
    assert sources()==summary["sources"]
    (CACHE/"data.json").write_text(json.dumps(summary,indent=2,sort_keys=True)+"\n")


if __name__=="__main__":
    build()
