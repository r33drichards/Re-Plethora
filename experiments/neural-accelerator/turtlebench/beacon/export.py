"""Export the same trained weights for CC's stock Cobalt string.unpack."""
from pathlib import Path

import numpy as np

from .policy import ACTIONS, WEIGHTS


def main():
    output = Path(__file__).with_name("builder.bin")
    with np.load(WEIGHTS, allow_pickle=False) as weights:
        assert list(weights["actions"]) == ACTIONS
        arrays = [weights[name] for name in "abcd"]
        assert [v.shape for v in arrays] == [(72, 48), (48,), (48, 20), (20,)]
        output.write_bytes(b"BML1" + b"".join(v.astype("<f4").tobytes() for v in arrays))
    print(output, output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
