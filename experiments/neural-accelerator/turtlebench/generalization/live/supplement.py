"""Post hoc live coverage of the two wordings absent from each pilot family."""
import argparse

from .task import HERE, compact, read

SITES = {1: 1, 6: 3}  # test site -> held-out wording index
OUTPUT = HERE / "supplement.json"


def build():
    design = read(HERE.parent / "results/design.json")
    pilot = read(HERE / "job.json")
    goals = design["wordings"]["test"]
    cases = []
    for row in design["layouts"]["test"]:
        if row["site"] in SITES:
            index = SITES[row["site"]]
            family = row["family"]
            cases.append(dict(id=f"{row['id']}-g{index}", family=family,
                              fixture=dict(row["fixture"], goal=goals[family][index]),
                              target=row["target"]))
    if len(cases) != 12:
        raise ValueError("Expected two cases per family")
    all_rows = pilot["cases"] + cases
    for family, texts in goals.items():
        rows = [r for r in all_rows if r["family"] == family]
        if len(rows) != 6 or {r["fixture"]["goal"] for r in rows} != set(texts):
            raise ValueError(f"Incomplete held-out wording coverage for {family}")
    return dict(cases=cases, profiles=pilot["profiles"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = compact(build()) + "\n"
    if args.check:
        if expected != OUTPUT.read_text():
            raise ValueError("Supplement differs from the reproducible selection")
    else:
        OUTPUT.write_text(expected)
    print("12 supplementary matched cases, 60 Minecraft sessions")
