"""Independent little-endian signed i32 projection from the pinned safetensors."""
import hashlib
import json
from pathlib import Path
import numpy as np

data = Path('upstream/TACT/docs/model/tact.safetensors').read_bytes()
sha256 = hashlib.sha256(data).hexdigest()
assert len(data) == 2397580
assert sha256 == '7c8503f2db49b1ef489e256bb0e50823e1a540a6ac0f1b8a9160b758ccb70897'
end = 8 + int.from_bytes(data[:8], 'little')
key = 'enc.block.self_attn.q.weight'
meta = json.loads(data[8:end])[key]
start, stop = meta['data_offsets']
weights = data[end+start:end+stop]
assert len(weights) == 65536
packed = np.frombuffer(weights, dtype=np.uint8)
codes = ((packed[:, None] >> np.arange(0, 8, 2)) & 3).reshape(512, 512)
matrix = np.where(codes >= 2, codes - 4, codes).astype(np.int32)
vector = (np.arange(512, dtype=np.int32) * 17 + 23) % 255 - 127
expected = matrix @ vector
folder = Path('floppy/test')
folder.mkdir(parents=True, exist_ok=True)
print(sha256, len(data), 'tact.safetensors')
print(key, meta)
for suf, payload in [('weights', weights), ('input', vector.astype('i1').tobytes()),
                     ('expected', expected.astype('<i4').tobytes())]:
    name = 'kernel.' + suf
    (folder/name).write_bytes(payload)
    print(hashlib.sha256(payload).hexdigest(), len(payload), name)
