"""Convert the trained policy to a compact f32 sidecar. No training or downloads."""
import hashlib
import json
from pathlib import Path
import numpy as np
from turtlebench.world import ACTIONS

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "models/adapter.npz"
TARGET = HERE / "adapter.f32"
SHAPES = {"mean": (512,), "0.weight": (128, 658), "0.bias": (128,),
          "2.weight": (80, 128), "2.bias": (80,), "4.weight": (20, 80), "4.bias": (20,)}


def export(source=SOURCE,target=TARGET):
    payload = bytearray(b"TBHEAD01")
    with np.load(source, allow_pickle=False) as src:
        assert list(src["actions"]) == ACTIONS
        for name, shape in SHAPES.items():
            a = src[name]
            if a.shape != shape or not np.isfinite(a).all():
                raise ValueError(f"Invalid {name}: {a.shape}")
            payload.extend(a.astype("<f4").tobytes(order="C"))
    metadata = dict(format="TBHEAD01 + row-major little-endian float32 arrays in listed order",
                    arrays=SHAPES, actions=ACTIONS, source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                    bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())
    target.write_bytes(payload)
    target.with_suffix(".json").write_text(json.dumps(metadata, indent=2)+"\n")
    print(target, len(payload), "bytes")


if __name__ == "__main__":
    export()
    export(SOURCE.with_name("robust.npz"), TARGET.with_name("robust.f32"))
