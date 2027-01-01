"""Build the offline corpus explorer. Run after exporting the training sets."""
from pathlib import Path
import json

HERE = Path(__file__).parent
EXPECTED = {"v4": (1238, 9303, 6), "v3": (1016, 5832, 6), "v2": (936, 3922, 6), "v1": (612, 2806, 2),
            "beacon": (108, 3156, 0)}


def main():
    data = {}
    for tag, (n, steps, wordings) in EXPECTED.items():
        path = HERE / "training_data" / (tag + ".jsonl")
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        if len(rows) != n or sum(len(r["plan"]) for r in rows) != steps:
            raise ValueError(f"Bad trajectory counts in {path}")
        if not all(len(r["goals"]) == wordings and r["plan"][-1] == "stop" for r in rows):
            raise ValueError(f"Check prompts and final actions in {path}")
        data[tag] = rows
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    source = (HERE / "training_view.template").read_text()
    (HERE / "training.html").write_text(source.replace("/*CORPUS*/", text))


if __name__ == "__main__":
    main()
