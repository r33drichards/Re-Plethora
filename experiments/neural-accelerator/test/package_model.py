#!/usr/bin/env python3
"""Prepare a CC floppy from the pinned TACT checkout. No Python dependencies."""
import hashlib
import json
from pathlib import Path
import shutil
import struct

root = Path(__file__).resolve().parents[1]
upstream = root / "upstream" / "TACT"
source = upstream / "docs" / "model"
out = root / "floppy" / "model"
out.mkdir(parents=True, exist_ok=True)

weights = (source / "tact.safetensors").read_bytes()
digest = hashlib.sha256(weights).hexdigest()
if len(weights) != 2397580 or digest != "7c8503f2db49b1ef489e256bb0e50823e1a540a6ac0f1b8a9160b758ccb70897":
    raise ValueError(f"unexpected TACT safetensors file: {len(weights)} bytes, {digest}")
cfg = json.loads((source / "config.json").read_text())
if cfg != dict(vocab=4096, d=512, heads=8, enc_iters=6, dec_iters=4, ffn_mult=2, act_bits=8):
    raise ValueError(f"unexpected model config: {cfg}")
print("TACT", digest, len(weights), "bytes", cfg)
(out / "tact.safetensors").write_bytes(weights)
shutil.copyfile(upstream / "LICENSE", out / "LICENSE")

# Lua slices original packed weights directly. Only the small RMS gains need
# conversion from half to single precision. Offsets are 1-based, inclusive.
data_begin = 8 + struct.unpack_from("<Q", weights)[0]
header = json.loads(weights[8:data_begin])
gains = bytearray()
fields = []
for name, tensor in header.items():
    if name == "__metadata__":
        continue
    a, b = (data_begin + offset for offset in tensor["data_offsets"])
    if tensor["dtype"] == "F32":
        value = repr(struct.unpack("<f", weights[a:b])[0])
    elif tensor["dtype"] == "U8":
        value = f'{{"weights",{a+1},{b}}}'
    elif tensor["dtype"] == "F16":
        start = len(gains) + 1
        gains.extend(struct.pack("<512f", *struct.unpack("<512e", weights[a:b])))
        value = f'{{"gains",{start},{len(gains)}}}'
    else:
        raise ValueError(tensor)
    fields.append(f'  ["{name}"]={value},\n')
(out / "manifest.lua").write_text("return {\n" + "".join(fields) + "}\n", encoding="ascii")
(out / "gains.f32").write_bytes(gains)

# Store UTF-8 token pieces as length-prefixed bytes. CC text I/O is not UTF-8.
pieces = json.loads((source / "tokenizer.json").read_text("utf-8"))
if len(pieces) != cfg["vocab"]:
    raise ValueError("bad vocabulary size")
with (out / "tokenizer.bin").open("wb") as f:
    for piece in pieces:
        encoded = piece.encode("utf-8")
        f.write(bytes([len(encoded)]) + encoded)
