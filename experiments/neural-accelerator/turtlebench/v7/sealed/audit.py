"""Structural checks of condition framing. No labels or plans enter deployment."""
from collections import Counter, defaultdict
import json
import re
from pathlib import Path

from .sites import FORMS


def audit():
    rows = json.loads(Path(__file__).with_name("benchmark.json").read_text())["cases"]
    frames = Counter()
    pairs, first = defaultdict(list), defaultdict(list)
    for row in rows:
        goal = row["fixture"]["goal"]
        [frame] = [i for i, form in enumerate(FORMS)
                   if re.match("^"+re.sub(r"\\\{.\\\}", ".+", re.escape(form)), goal)]
        truth = row["truth"]
        frames[frame, truth] += 1
        pairs[row["pair"]].append(frame)
        template = FORMS[frame].lower()
        first[row["pair"], row["slot"]].append((template.index("{a}") < template.index("{b}")) == truth)
    assert all(sorted(used) == list(range(8)) for used in pairs.values())
    return dict(per_frame_true_false=[[frames[i, True], frames[i, False]] for i in range(8)],
                frame_majority_ceiling=sum(max(frames[i, True], frames[i, False]) for i in range(8)),
                first_option_hits=sum(sum(pair) for pair in first.values()),
                first_option_paired_hits=sum(all(pair) for pair in first.values()))


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
