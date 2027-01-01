"""Did the physical result realize the effect the policy actually committed to?

Reconstruct targets from a frozen goal and the opening heading. Only the independent
final world receipt supplies the observed result. No target action or grader result
enters this check. A goal can be achieved and still be the wrong one for a prompt.
"""
from collections import Counter
import json
import sys

from .jobs import HERE, PROFILES, read
from .comparison import SIZES

ROOT=HERE/"results/v26live"
FRONT=dict(north=(0,-1), south=(0,1), east=(1,0), west=(-1,0))
LOCAL=dict(front=[1,0,0], right=[0,0,1], back=[-1,0,0], left=[0,0,-1], above=[0,1,0], below=[0,-1,0])


def inspect(row):
    start=row["trace"][0]
    route=start["routing"]
    goal=route["objective"]
    assert route["method"] in ("framed","math")
    assert route["program"]["goals"][int(not route["truth"])]==goal
    before=start["obs"]
    after=row["after"]
    a,b,c=before["pos"]
    x,z=FRONT[before["facing"]]

    def world(vector):
        forward,up,right=vector
        return [a+x*forward-z*right, b+up, c+z*forward+x*right]

    verb=goal["verb"]
    assert goal["offset"]==LOCAL[goal["direction"]]
    assert goal["finish"]==(goal["offset"] if verb=="move" else [0,0,0])
    target=world(goal["offset"])
    finish=world(goal["finish"])
    old=next((v[3] for v in before["blocks"] if [a+v[0],b+v[1],c+v[2]]==target),"air")
    block=next((o["name"].removeprefix("minecraft:") for o in after["blocks"]
                if [o[k] for k in "xyz"]==target),"air")
    if verb=="dig":
        assert goal["effect"]=="clear"
        effect=old!="air" and block=="air"
    elif verb=="place":
        assert goal["material"] and goal["material"]==goal["effect"]
        effect=old!=goal["material"] and block==goal["material"]
    else:
        assert verb=="move" and goal["effect"]=="occupy" and target==finish
        effect=after["pos"]==target
    pose=after["pos"]==finish
    return dict(target=target,before=old,after=block,position=after["pos"],expected=finish,
                effect=effect,pose=pose,realized=effect and pose)


def summarize(rows):
    counts=Counter()
    misses=[]
    for row in rows:
        route=row["trace"][0]["routing"]
        method=route.get("method")
        if method=="abstain":
            assert len(row["trace"])==1 and row["trace"][0]["action"]=="stop"
            counts["abstain"]+=1
            counts["accepted_stop"]+=row["success"]
            continue
        if method not in ("framed","math"):
            continue
        state=inspect(row)
        counts[method]+=1
        counts["committed"]+=1
        counts[route["objective"]["verb"]]+=1
        counts["realized"]+=state["realized"]
        counts["passed"]+=row["success"]
        counts["realized_but_failed"]+=state["realized"] and not row["success"]
        if not state["realized"]:
            misses.append(dict(id=row["id"],chosen=route["job"],**state))
    return dict(counts,misses=misses)


def audit():
    suites={}
    for suite,n in SIZES.items():
        suites[suite]={}
        for m in PROFILES:
            rows=read(ROOT/suite/m/"combined.json")["cases"]
            assert len(rows)==n
            result=summarize(rows)
            suites[suite][m]=result
    return dict(suites=suites,criterion="Selected cell change or occupancy and final position only. "
                "The Minecraft grader additionally checks the requested task, inventory, other cells and stopping.")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    result=audit()
    dest=HERE/"effects.json"
    if "--check" in sys.argv:
        assert result==read(dest)
    else:
        with dest.open("x") as stream:
            stream.write(json.dumps(result,indent=2,sort_keys=True)+"\n")
    for name,data in result["suites"].items():
        print(name,{m:(v.get("committed",0),v.get("realized",0),v.get("realized_but_failed",0))
                    for m,v in data.items()})
