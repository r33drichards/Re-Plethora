"""Measure disk storage separately from the neural capacity diagnostic."""
import argparse
import json
from pathlib import Path
import numpy as np

from ..v6.footprint import measure
from ..mc_harbor.v4 import read, digest
from .policy import HERE, WEIGHTS


def capacity(config=None):
    base=measure(config)
    data=read(HERE/"training.json")
    assert digest(WEIGHTS)==data["checkpoint_sha256"]
    assert data["parent"]==base["policy"]["sha256"]
    with np.load(WEIGHTS) as z:
        dense=sum(z[k].nbytes for k in z.files if k.startswith(("motor.","choice.")))
    assert dense==data["trainable"]*4
    quota=base["quotas_bytes"]["computer_space_limit"]
    prior=base["layouts"]["dynamic_goal_minimum_before_code"]["bytes"]
    conditions={}
    for w in data["widths"]:
        group=[r for r in data["screen"] if r["width"]==w]
        assert {r["seed"] for r in group}==set(data["seeds"])
        metrics={}
        for key in ("conditional","paired","direct","general","execution","choice"):
            values=[r["development"][key] for r in group]
            rates=[v["passed"]/v["n"] for v in values]
            metrics[key]=dict(passed=[v["passed"] for v in values],n=values[0]["n"],
                              mean_fraction=sum(rates)/len(rates))
        conditions[str(w)]=dict(parameters=group[0]["parameters"],
                               additional_dense_bytes=4*group[0]["parameters"],
                               seeds=[r["seed"] for r in group],development=metrics)
    return dict(widths=conditions,checkpoint_sha256=data["checkpoint_sha256"],
                frozen_checkpoint_bytes=base["policy"]["npz_file_bytes"],
                extension_checkpoint_bytes=WEIGHTS.stat().st_size,
                extension_dense_bytes=dense,
                minimum_full_dynamic_bytes_before_code=prior+dense,
                internal_bytes=quota,ordinary_floppy_bytes=base["quotas_bytes"]["floppy_space_limit"],
                excess_bytes=prior+dense-quota,encoder_bytes=base["tact"]["encoder_tensor_bytes"],
                method="Retain the current dense float32 controllers, packed V4 support, "
                       "TACT encoder tensors and tokenizer. Skip the unused pending head. "
                       "Estimates exclude code, metadata, working memory and filesystem overhead. "
                       "V8 requires the parent policy and TACT. No native V8 port was run. "
                       "Development means are over two seeds, using the same examples for each width.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config",type=Path)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    result=capacity(args.config)
    path=HERE/"capacity.json"
    if args.check:
        assert result==read(path)
    else:
        path.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print({k:v for k,v in result.items() if k.endswith("bytes") or k.endswith("before_code")})
