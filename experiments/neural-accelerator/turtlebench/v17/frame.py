"""Learned segmentation and compilation into explicit branch-specific goals."""
from dataclasses import asdict, dataclass
import torch
from ..v8.spatial import WORDS, BUILD, JOBS
from ..v9.slots import structure, features
from ..v10.spatial import expression
from ..v11.binding import scoped

IGNORE, TEST, ACTION, CUE = range(4)
OFFSETS = ((1,0,0), (0,0,1), (-1,0,0), (0,0,-1), (0,1,0), (0,-1,0))


@dataclass(frozen=True)
class Goal:
    """A desired change in the turtle's opening coordinate frame."""
    verb: str
    direction: str
    material: str
    start: int
    end: int

    def job(self):
        op = (2+BUILD.index(self.material) if self.verb=="place"
              else ("dig","move").index(self.verb))
        return 6*op + WORDS.index(self.direction)

    def describe(self):
        offset = list(OFFSETS[WORDS.index(self.direction)])
        target = self.material if self.verb=="place" else ("clear" if self.verb=="dig" else "occupy")
        return dict(**asdict(self),offset=offset,effect=target,
                    finish=offset if self.verb=="move" else [0,0,0])


def interval(regions):
    """Best contiguous test span. Occasional isolated unknowns are permitted."""
    score = best = start = 0
    span = None
    for i,region in enumerate(regions):
        score += (-1,2,-4,-3)[region]
        if score > best:
            best,span = score,(start,i+1)
        if score <= 0:
            start,score = i+1,0
    return span


def mask(tags,tokens,regions,span):
    start,end = span
    result = []
    for i,(t,r) in enumerate(zip(scoped(tags,tokens),regions,strict=True)):
        if start<=i<end:
            keep = t.startswith(("k.","q.","s.","o.")) or t in ("pivot","unsupported")
        else:
            keep = (r==ACTION and t.startswith(("a.","b.","d."))) or (r==CUE and t.startswith("c."))
        result.append(t if keep else "_")
    return result


def objectives(tags):
    verbs = [i for i,t in enumerate(tags) if t.startswith("a.")]
    if len(verbs)!=2:
        return
    result=[]
    for i,end in zip(verbs,[verbs[1],len(tags)]):
        verb = tags[i][2:]
        directions=[j for j in range(i+1,end) if tags[j].startswith("d.")]
        if len(directions)!=1:
            return
        j=directions[0]
        mats=[k for k in range(i+1,end) if tags[k].startswith("b.")]
        if verb=="place" and len(mats)!=1:
            return
        material=tags[mats[0]][2:] if verb=="place" else ""
        result.append(Goal(verb,tags[j][2:],material,i,max([j]+mats)+1))
    if result[0].job()!=result[1].job():
        return result


def compile_frame(tags,tokens,regions,slot,*,use_boundaries=True):
    span=interval(regions)
    if not span:
        return
    labels=mask(tags,tokens,regions,span) if use_boundaries else scoped(tags,tokens)
    if "unsupported" in labels:
        return
    expr=expression(labels)
    if not expr:
        return
    candidates=objectives(labels)
    if not candidates:
        return
    stream=structure(labels,tokens)
    logits=slot(torch.tensor(features(stream))).tolist()
    reverse=logits[0][1]+logits[1][0] > logits[0][0]+logits[1][1]
    goals=candidates[::-1] if reverse else candidates
    return dict(**expr,regions=regions,span=list(span),goals=[g.describe() for g in goals],
                true_job=goals[0].job(),false_job=goals[1].job(),text_order=[JOBS[g.job()] for g in candidates],
                structure=stream,slot_logits=logits)
