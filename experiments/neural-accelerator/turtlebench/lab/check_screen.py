"""Read-only development audit. --replay requires the final search freeze.

Run from neural-accelerator with deps/harbor/bin/python -B -m turtlebench.lab.check_screen.
No training, selection, Minecraft runs, or access to the new blind cases.
"""
import argparse
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
import json
import operator
import os
from pathlib import Path
import re

for key in ("TACT_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

from ..v5.data import digest, identifiers, norm, read
from ..v8.corpus import banned
from ..v8.spatial import JOBS, KEYS, scene
# These hand-written oracles read raw fixtures. Neither executes a teacher or a model.
from ..v8.test_curriculum import endpoint, measured, names
from ..world import ACTIONS, World, compact, verify

HERE = Path(__file__).resolve().parent
BLIND_HASH = "7b337d27e418fc69fec0d6228f1853c715a32f0652db8785c88007cd32f80497"
OPS = (operator.gt, operator.lt, operator.eq)


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def lines(path):
    with gzip.open(path) as src:
        return list(map(json.loads, src))


def prompt_hash(goal):
    return sha256(norm(goal).encode()).hexdigest()


def signatures(worlds):
    values = [identifiers(w) for w in worlds]
    return ({sha256(compact(g).encode()).hexdigest() for g,_ in values},
            {sha256(v).hexdigest() for _,v in values})


def lexical(train, goals):
    def tokens(text):
        return re.findall("[a-z0-9]+",text.lower())

    def ngrams(texts,n):
        return {tuple(seq[i:i+n]) for text in texts for seq in [tokens(text)]
                for i in range(len(seq)-n+1)}

    known = {prompt_hash(g) for g in train}
    vocab = ngrams(train,1)
    bigrams = ngrams(train,2)
    result = {}
    for label, texts in goals.items():
        words, pairs = ngrams(texts,1), ngrams(texts,2)
        result[label] = dict(prompts=len(texts), distinct=len(set(map(prompt_hash,texts))),
                             exact_matches=sum(prompt_hash(t) in known for t in texts),
                             vocabulary=len(words), unseen_words=sorted(w[0] for w in words-vocab),
                             prompts_with_unseen_words=sum(bool(ngrams([t],1)-vocab) for t in texts),
                             bigrams=len(pairs), unseen_bigrams=len(pairs-bigrams))
    return result


def check_exclusions(training, data):
    # Older holdouts supply only the exclusion sets already used by V8. The
    # blind and transfer comparisons use manifests only. Never read answers.
    excluded = banned()
    seal = HERE/"blind/manifest.json"
    check(digest(seal) == BLIND_HASH,"Different blind manifest")
    excluded["blind"] = tuple(set(read(seal)[f+"_hashes"]) for f in ("geometry","vector","prompt"))
    geometry, legacy = signatures(w for d in data for w in d["worlds"])
    examples, dev = set(map(prompt_hash,training)), {prompt_hash(d["goal"]) for d in data}
    check(not examples & dev and len(dev)==len(data),"Duplicated development text")
    hits = {k:dict(geometry=len(g & geometry), legacy_197=len(v & legacy),
                   screen_text=len(t & dev), expression_text=len(t & examples))
            for k,(g,v,t) in excluded.items()}
    check(not any(any(r.values()) for r in hits.values()),("Holdout collision",hits))
    return dict(distinct_geometry=len(geometry), distinct_legacy_197=len(legacy), overlaps=hits)


def shifted_operand(key):
    if key.isdigit():
        return key
    if key in ("first","second"):
        return "the size of your "+key+" stack"
    suffix = {"total":"", "left":" to the left", "right":" to the right",
              "west_edge":" in the leftmost column", "east_edge":" in the rightmost column",
              "near":" in the closest row", "far":" in the farthest row",
              "center":" in the middle column"}
    name,part = key.split(".")
    return "the number of "+name.removesuffix("_block")+" blocks"+suffix[part]


def check_language(row, original, candidate):
    text = row["goal"].lower()
    first,second,rel = original["query"]
    left,right = KEYS[first],KEYS[second]
    if row["variant"] == "familiar":
        check(row["goal"]==candidate["goal"],"Wrong familiar wording")
        ops = (("is greater than","exceeds","is more than","is above"),
               ("is below","is smaller than","is less than","is under"),
               ("is exactly","equals","is equal to","matches"))
        check(any(f"{x} {op} {y}" in text for x in names(left) for op in ops[rel]
                  for y in names(right)),"Wrong familiar condition")
        tokens = list(re.finditer("[a-z0-9]+",text))
        start = tokens[candidate["positions"][0]].start()
        actions = {"dig":"mine dig extract remove break take gather harvest reap cut pick",
                   "move":"shift travel go move fly step walk advance",
                   "place":"place put install lay set add build"}
        directions = dict(front="forward ahead front",right="right rightward",
                          left="left leftward",back="behind rear back backward",
                          above="above up overhead upward",below="below down underfoot under downward")
        for idx,job in zip(candidate["positions"],candidate["options"],strict=True):
            op,side = JOBS[job].split()
            token = tokens[idx]
            expected = op if op in actions else "place"
            check(token.group() in actions[expected].split(),"Wrong familiar action")
            clause = re.split(r"[,.?]|\b(?:if|when|unless)\b", text[token.end():])[0].split()
            check(set(clause) & set(directions[side].split()),"Wrong familiar direction")
            if expected=="place":
                check(op in clause or op=="bricks" and "brick" in clause,"Wrong material")
        reverse = "unless" in text or "if false," in text[:start] or "if not," in text[:start]
        check(reverse == bool(candidate["inverted"]),"Wrong familiar branch order")
        return
    a,b = map(shifted_operand,(left,right))
    op = ("is larger than","is smaller than","equals")[rel]
    if row["variant"] == "arithmetic":
        comparisons = [f"{a} minus {b} {op} zero",f"the difference between {a} and {b} {op} 0"]
    else:
        comparisons = [f"{a} {op} {b}"]
    check(any(c in text for c in comparisons),"Wrong shifted condition")
    clauses = []
    for job in row["jobs"]:
        operation,side = JOBS[job].split()
        verb = {"dig":"harvest the wheat" if row["domain"]=="farm" else "mine the ore",
                "move":"move one block"}.get(operation,"place one "+operation+" block")
        position = dict(front="ahead",left="to your left",right="on your right",
                        above="above you",below="underneath you",back="directly behind you")
        clauses.append(text.index(verb+" "+position[side]))
    check((clauses[0]>clauses[1]) == ("if false," in text), "Reversed shifted instructions")


def contracts(data):
    dev = HERE.parent/"v8/data/dev.jsonl.gz"
    check(digest(dev)==read(dev.parent/"manifest.json")["files"][dev.name],"V8 dev changed")
    source = {g["site"]:g for g in lines(dev)}
    goals,layouts = defaultdict(list), defaultdict(set)
    check(Counter(r["variant"] for r in data)==dict(familiar=160,paraphrase=160,arithmetic=160),
          "Unexpected screen coverage")
    differences = Counter()
    for row in data:
        site, variant = row["site"],row["variant"]
        original = source[site]
        options = [q for q in original["choices"] if q["plans"]==row["plans"]]
        check(len(options)==1 and original["domain"]==row["domain"], ("Unmatched source",site))
        task = options[0]
        check_language(row,original,task)
        goals[variant].append(row["goal"])
        layouts[variant].add(compact(row["worlds"]))
        check(len(set(row["jobs"]))==2 and len(row["worlds"])==2,"Degenerate paired jobs")
        left,right,relation = original["query"]
        for i,(f,job,plan) in enumerate(zip(row["worlds"],row["jobs"],row["plans"],strict=True)):
            x,y = (measured(f,KEYS[j]) for j in (left,right))
            truth = OPS[relation](x,y)
            check(truth==(i==0),("No query flip",site))
            branch = int(not truth) ^ task["inverted"]
            check(job==task["options"][branch],("Wrong job",site))
            target = endpoint(f,job)
            good = verify(f,target,plan)
            bad = verify(f,target,row["plans"][1-i])
            check(good["success"] and bad["legal"] and bad["stopped"] and not bad["errors"]
                  and not bad["success"],("Invalid teacher or swapped plan",site))
            differences["valid_teachers"] += 1
            differences["wrong_twins_rejected"] += 1
            if "the difference between" in row["goal"].lower():
                differences["difference_wording_episodes"] += 1
                differences["truth_differs_if_absolute"] += int(truth != OPS[relation](abs(x-y),0))
    train = [r["goal"] for r in lines(HERE/"expressions.jsonl.gz")]
    check(len(train)==12000,"Expression corpus changed")
    screen = dict(contracts=dict(differences),lexical=lexical(train,goals),
                  collisions=check_exclusions(train,data),
                  distinct_source_sites=len({r["site"] for r in data}),
                  arithmetic_paraphrase_shared_starts=len(layouts["arithmetic"] & layouts["paraphrase"]))
    return screen


def rollout(model, goal, fixture, job):
    """Use the policy's public single-observation loop. No commit or oracle shortcut."""
    model.reset()
    world = World(fixture)
    visited = set()
    actions = []
    for _ in range(fixture["budget"]):
        obs = world.observe()
        state = compact(obs)
        if state in visited:
            break
        visited.add(state)
        action = ACTIONS[int(model.logits([(goal,obs)])[0].argmax())]
        actions.append(action)
        try:
            ok = world.step(action)
        except (ValueError, KeyError, AssertionError):
            break
        if not ok or world.stopped:
            break
    target = endpoint(fixture,job)
    allowed = Counter((op,tuple(pos)) for op,pos in target["allowed"])
    success = (world.stopped and not world.errors and world.state()==target["state"]
               and Counter(world.edits)==allowed)
    return dict(chosen=model.job, passed=bool(success), target=job, path=actions)


def repeat(model, data, evidence, logged):
    totals = defaultdict(Counter)
    for row, records in zip(data, evidence, strict=True):
        stats = totals[row["variant"]]
        runs, controls = [], []
        for f,job,record in zip(row["worlds"],row["jobs"],records,strict=True):
            # One irrelevant log high above the workspace. The actual state and
            # target both contain it. It has no effect on permitted job outcomes.
            cell = [7,2,6]
            check(all(b[:3]!=cell for b in f["blocks"]),"Control overlaps the fixture")
            changed = dict(f,blocks=f["blocks"]+[[*cell,"oak_log"]])
            counts = [scene(World(world).observe())[1] for world in (f,changed)]
            check((counts[0]==counts[1]).all(),"Control changed a measured quantity")
            normal = rollout(model,row["goal"],f,job)
            check(all(normal[k]==record[k] for k in ("chosen","passed","target")),
                  ("Unexpected independent outcome",row["site"],row["variant"]))
            control = rollout(model,row["goal"],changed,job)
            stats["job_changes"] += int(normal["chosen"]!=control["chosen"])
            stats["path_changes"] += int(normal["path"]!=control["path"])
            stats["pass_changes"] += int(normal["passed"]!=control["passed"])
            stats["requests"] += 1
            runs.append(normal)
            controls.append(control)
        stats["pairs"] += 1
        for prefix,values in (("",runs),("control_",controls)):
            stats[prefix+"both_chosen"] += int(all(r["chosen"]==r["target"] for r in values))
            stats[prefix+"both"] += int(all(r["passed"] for r in values))
            stats[prefix+"passed"] += sum(int(r["passed"]) for r in values)
    for variant,stats in totals.items():
        check(all(stats[k]==logged[variant][k] for k in ("pairs","passed","both","both_chosen")),
              ("Aggregate differs from ledger",variant))
    return dict(totals)


def replay(data):
    freeze = read(HERE/"freeze.json")
    ledger = read(HERE/"ledger.json")
    check(any(r["mode"]=="ignore" for r in ledger),"Expected the second, final screen")
    check(digest(HERE/"champion.npz")==freeze["checkpoint_sha256"],"Champion changed")
    for key in ("screen.jsonl.gz","expressions.jsonl.gz","ledger.json","decisions.json.gz",
                "policy.py","reader.py","../v8/policy.npz","../v6/policy.npz"):
        check(digest(HERE/key)==freeze["sha256"][key],("Changed freeze input",key))
    with gzip.open(HERE/"decisions.json.gz") as f:
        evidence = json.load(f)
    winner = freeze["winner"]
    from ..v8.policy import Policy as V8
    from .policy import Policy
    base = V8()
    selected = Policy(engine=base.parent.engine)
    selected.parent.cache = base.parent.cache
    stats = {r["name"]:r["stats"] for r in ledger}
    return dict(winner=winner,checkpoint=freeze["checkpoint_sha256"],
                v8=repeat(base,data,evidence["baseline"],stats["baseline"]),
                champion=repeat(selected,data,evidence[winner],stats[winner]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay",action="store_true",help="Verify final policy and V8 through logits")
    args = parser.parse_args()
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    data = lines(HERE/"screen.jsonl.gz")
    report = contracts(data)
    if args.replay:
        with torch.inference_mode():
            report["replay"] = replay(data)
    print(json.dumps(report,indent=2,sort_keys=True))


if __name__ == "__main__":
    main()
