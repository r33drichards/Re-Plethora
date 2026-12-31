"""Post-selection diagnostics of text reaching the V8 router and job selector."""
from collections import Counter
import argparse
import json
import re
from pathlib import Path

from .corpus import HERE, rows
from .jobs import RESULTS, read, digest
from .net import tokenize, VOCAB


def summarize(texts, trained=None):
    words, codes, patterns = Counter(), set(), set()
    for text in texts:
        ids = tuple(tokenize(text))
        terms = re.findall("[a-z0-9]+", text.lower())
        assert len(terms) == len(ids)
        words.update(terms)
        codes.add(ids)
        patterns.update(zip(ids, ids[1:], ids[2:], ids[3:], ids[4:]))
    unknown = Counter({term: n for term, n in words.items() if term not in VOCAB})
    stats = dict(
        prompts=len(texts), encoded_prompts=len(codes), tokens=words.total(),
        missing=unknown.total(), missing_fraction=unknown.total()/words.total(),
        missing_words=dict(sorted(unknown.items())), distinct_windows=len(patterns),
        windows_seen_in_curriculum=len(patterns & trained) if trained is not None else None,
    )
    return stats, patterns


def analyze(folder):
    training, dev = [
        {q["goal"] for group in rows(name) if group["stage"] for q in group["choices"]}
        for name in ("train", "dev")
    ]
    train, windows = summarize(training)
    stats = dict(train=train, dev=summarize(dev, windows)[0])
    for name in ("rules", "transfer"):
        data = read(folder / name / "v8" / "combined.json")
        assert data["checkpoint_sha256"] == digest(HERE / "policy.npz")
        texts = {case["trace"][0]["request"] for case in data["cases"]}
        assert training.isdisjoint(texts) and dev.isdisjoint(texts)
        stats[name] = summarize(texts, windows)[0]
    return dict(
        method="Distinct complete prompts, including stop and pose instructions. "
               "Train and dev include only the conditional stages of the new curriculum. "
               "Unknown terms share one token in the V8 decision model. This does not measure "
               "the frozen TACT tokenizer on the general route. Windows count distinct sequences "
               "of five unpadded token IDs, the kernel width of the text convolution. "
               "Coverage is descriptive and does not measure the cause of a failure.",
        sources=stats,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=RESULTS / "v8live")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = analyze(args.archive)
    path = args.archive / "language.json"
    if args.check:
        if read(path) != report:
            raise ValueError("Stale text diagnostics")
    else:
        path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    for name, row in report["sources"].items():
        print(name, {k: v for k, v in row.items() if k != "missing_words"})
