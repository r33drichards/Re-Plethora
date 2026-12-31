"""Generate four-way contrasts with known clause boundaries from synthetic templates only."""
from functools import lru_cache
from pathlib import Path
from random import Random
import sys

from ..world import compact
from ..v8.corpus import store, norm, h, read
from ..v9.language import unpack, job, predicate, load
from ..v9.slots import words
from ..v10.spatial import expression, action_jobs
from ..v11.language import test, CUES, EXTRA
from ..v11.development import exclusions as prior
from ..v11.curriculum import curriculum
from .frame import IGNORE, TEST, ACTION, CUE

HERE=Path(__file__).resolve().parent
CACHE=HERE.parents[1]/"deps/v17-cache"
DEV=HERE/"development.jsonl.gz"
PARTS=(16000,12000,12000,12000)
FILES=[HERE/f"training-{i+1}.jsonl.gz" for i in range(len(PARTS))]


@lru_cache(None)
def exclusions():
    # Hashes are the only interface to the tenth suite during development.
    old=prior()
    m=read(HERE/"sealed/manifest.json")
    return tuple(s | set(m[field+"_hashes"]) for s,field in
                 zip(old,("geometry","vector","prompt","panel"),strict=True))


def intro(r,level):
    adj=r.choice(["distant","nearby","first","far","right","left","upper","outer","lower","gold","final","old"])
    noun=r.choice(["display","screen","board","panel","indicator","diagram","array","field","wall","grid"])
    thing=f"the {adj} {noun}"
    base=["", "Observe the board.", "Before acting,","Using your opening reading,",
          f"Use {thing}.",f"Scan {thing} before moving.",f"Look at {thing}, then",
          f"On {thing},","Keep all other blocks intact.",f"Go by {thing} only."]
    if level>1:
        base += [f"Use {thing} as a guide.",f"Take a snapshot of {thing} before you start.",
                 f"Do not move toward {thing}.",f"Read {thing} first.",f"Check {thing} from here.",
                 f"With {thing} in view,",f"Ignore {thing}.",f"The {adj} {noun} is the reference.",
                 f"Do not dig at {thing}.","Move nothing until you finish counting.",
                 "Do not use the color of your left tool.","The first command may be the wrong one."]
    if level>=3:
        base += [f"The {adj} {noun} has two parts.",f"Do not count {thing} twice.",
                 "The previous job was to move back.","A gold token marks the starting square.",
                 f"Leave {thing} alone.","Do not place glass here unless selected.",
                 "Iron and gold can both appear on your route.",f"Take {thing} as your source.",
                 f"Read from {thing} without taking a step.",f"Work only with {thing}."]
    return r.choice(base)


def segment(row,kind,s):
    if not s:
        return
    text,labels=unpack(s)
    row["chunks"].append(text)
    row["tags"].extend(labels)
    row["regions"].extend([kind]*len(labels))


def group(r,level):
    cond=curriculum(r,level) if r.random()<.20 else test(r,level)
    if r.randrange(18)==0:
        cond=predicate(r,True)
    commands=job(r),job(r)
    prefix=intro(r,level)
    middle=""
    if level>=4:
        # Development revealed distractors that looked like perfectly legal
        # commands. Give the reader hard negatives adjacent to real jobs.
        obsolete,_=unpack(job(r))
        metal=r.choice(["iron","diamond","gold","emerald","stone"])
        distract=r.choice([
            f"Do not {obsolete}.",f"A notice says {obsolete}. Ignore it.",
            f"Yesterday you had to {obsolete}.",f"Cancel the earlier order to {obsolete}.",
            f"Your previous plan was to {obsolete}.",f"Skip the old request to {obsolete}.",
            f"Keep the {metal} blocks in the display intact.",f"The {metal} blocks are for counting only.",
            f"Never disturb the {metal} row.",f"Do not take the {metal} on the right.",
            f"The {metal} blocks serve as examples.", "The left and right edges are protected.",
            "Both left and right lanes must be preserved.","Keep the first and second slots in mind.",
            "Leave the nearest and farthest rows of the panel intact.","Look to the left and right before deciding.",
            "The warning on the right is out of date.","A distant panel contains the readings.",
            "Treat the screen as a reference only.","Do not go near the display."])
        if r.random()<.65:
            prefix=distract
        else:
            middle=distract
    closing=r.choice(["","Leave the rest untouched.","Keep your slot and heading.",
                      "Stop in your initial orientation.","Preserve your starting direction.",
                      "Finish with your original slot.","Do not move any other blocks."])
    opening=r.choice(["Check whether","Test this claim.","Evaluate this.","Determine if","Is it true that",
                      "Decide whether","The question is whether","Ask yourself if","", "Consider this."])
    cues=r.choice(CUES if level==1 else CUES+EXTRA+MORE)
    mode=r.randrange(9 if level==1 else 13)
    punct=r.choice([".",";",", then",". Next",", and"])
    pairs=[]
    for inverse,swap in ((0,0),(0,1),(1,0),(1,1)):
        out=dict(tags=[],regions=[],chunks=[])
        add=lambda k,s:segment(out,k,s)
        add(IGNORE,prefix)
        i=swap^inverse
        def command(index,is_suffix):
            verb=commands[index^inverse]
            answer=cues[index]
            if is_suffix:
                add(ACTION,verb)
                add(CUE,answer)
            else:
                add(CUE,answer)
                add(IGNORE,",")
                add(ACTION,verb)
        if mode<2:
            marker=("unless:c.unless" if swap else "if:c.if")
            if level>1 and swap and r.random()<.5:
                marker="except:c.unless when"
            if mode==1:
                add(ACTION,commands[i])
            add(CUE,marker)
            add(TEST,cond)
            if mode==0:
                add(IGNORE,",")
                add(ACTION,commands[i])
            add(IGNORE,punct)
            add(CUE,r.choice(["otherwise:c.other","in any other:c.other case","else:c.other"]))
            add(ACTION,commands[1-i])
        else:
            if mode in (10,11):
                command(swap,mode==11)
                add(IGNORE,punct)
                command(1-swap,mode==11)
                add(IGNORE,". Here is the test.")
            add(IGNORE,middle)
            add(IGNORE,opening)
            add(TEST,cond)
            if mode not in (10,11):
                add(IGNORE,r.choice([".","?",";"]))
                if level>=3 and r.random()<.25:
                    add(IGNORE,r.choice(["Use the result once.","Now choose a task.","Keep the panel unchanged."]))
                command(swap,mode in (3,5,7,9))
                add(IGNORE,punct)
                command(1-swap,mode in (3,4,7,8))
        add(IGNORE,".")
        add(IGNORE,closing)
        out["goal"]=" ".join(out.pop("chunks")).replace(" .",".").replace(" ,",",").replace(" ;",";").replace(" ?","?")
        assert len(words(out["goal"]))==len(out["tags"])==len(out["regions"])
        jobs=action_jobs(out["tags"])
        if not jobs:
            return
        out["blocked"]="unsupported" in out["tags"]
        expr=expression(out["tags"])
        if not expr and not out["blocked"]:
            return
        out.update(slots=[swap,1-swap],true_job=jobs[swap],false_job=jobs[1-swap],inverse=inverse)
        pairs.append(out)
    assert pairs[0]["true_job"]==pairs[1]["true_job"]==pairs[2]["false_job"]==pairs[3]["false_job"]
    return pairs


MORE=[("when the answer is yes:c.yes","when the answer is no:c.no"),
      ("with a true:c.yes result","with a false:c.no result"),
      ("in case of success:c.yes","in case of failure:c.no"),
      ("if the comparison holds:c.yes","if it is not:c.no satisfied"),
      ("for agreement:c.yes","for disagreement:c.no"),
      ("if this checks out:c.yes","if this does not:c.no"),
      ("on acceptance:c.yes","on refusal:c.no"),
      ("where the claim stands:c.yes","where the claim fails:c.no"),
      ("when valid:c.yes","when invalid:c.no"),
      ("if the result is positive:c.yes","if the result is negative:c.no")]


def create(n,check):
    used=set(exclusions()[2])
    used.add(h(norm((HERE/"port/boundary-goal.txt").read_text().strip())))
    for i in range(1,n):
        used.update(h(norm(x["goal"])) for x in load(FILES[i-1]))
    r=Random(170019+n)
    out=[]
    while len(out)<PARTS[n-1]:
        batch=group(r,n)
        if batch:
            keys={h(norm(x["goal"])) for x in batch}
            if len(keys)==4 and used.isdisjoint(keys):
                out.extend(batch)
                used.update(keys)
    print(n,len(out),store(FILES[n-1],"".join(compact(x)+"\n" for x in out),check),flush=True)


if __name__=="__main__":
    for i in range(1,len(FILES)+1):
        create(i,"--check" in sys.argv)
