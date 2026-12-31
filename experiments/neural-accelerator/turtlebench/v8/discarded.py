"""Account for the discarded transfer batch separately from all scored worlds."""
from .collect import RESULTS, SUITE, check_server, check_stack, datasets, deployment, partition, read, validated


def check():
    if not __debug__:
        raise RuntimeError("Audit requires Python assertions")
    original = RESULTS / "discarded" / "world-4"
    replacement = RESULTS / "v8live" / "world-4"
    check_server(original, True)
    spec = partition(datasets())[4]
    assert read(original / "spec.json") == spec == read(replacement / "spec.json")
    for path in ("sha256.json", SUITE + "/model.json"):
        assert read(original / path) == read(replacement / path)
    assert read(original / SUITE / "model.json") == deployment(spec["weights"], True)
    job = spec["cases"], spec["profiles"]
    check_stack(original, True, False, job)
    bad = []
    for src in (original, replacement):
        _, scored = validated(SUITE, src / SUITE, src / "ledger", job, archived=True)
        assert sum(map(len, scored.values())) == 384
        for model, rows in scored.items():
            for case in rows:
                errors = [s for s in case["errors"] if s.startswith("starting ")]
                if errors:
                    bad.append((src, model, case["session"], case["id"], errors))
    assert bad == [
        (original, m, n, "match-green-05-a-1", ["starting blocks", "starting drops"])
        for m, n in [("v6", 198), ("v7", 199)]
    ]
    print("384 trials excluded, including two invalid starts. Replacement has 384 valid starts.")


if __name__ == "__main__":
    check()
