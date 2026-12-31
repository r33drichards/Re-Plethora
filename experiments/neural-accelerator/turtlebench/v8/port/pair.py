"""Two extra onboard GameTests of a familiar form. Never pooled with the Harbor runs."""
import argparse
from pathlib import Path
import json
import shutil

from .export import HERE, ROOT, files, write, manifest, CAPACITY
from ..jobs import read, digest

GOAL = ("If the count of gold blocks is greater than two, mine the ore directly ahead. "
        "Otherwise dig the ore above. Leave all other blocks alone.")


def fixture(n):
    return dict(goal=GOAL, facing="north", fuel=30,
                blocks=[[0,0,-1,"iron_ore"], [0,1,0,"iron_ore"]] +
                       [[i-2,0,-4,"gold_block" if i<n else "stone"] for i in range(5)])


def source():
    src = (HERE.parents[1] / "onboard/Onboard.java").read_text().replace("8388608L","7000000L")
    start = src.index("                boolean valid=")
    end = src.index('                System.out.println("ONBOARD VERIFIED=', start)
    return src[:start]+"""                int count=0;
                for(int x=-2;x<=2;x++) if(level.getBlockState(ORIGIN.offset(x,0,-4)).is(Blocks.GOLD_BLOCK)) count++;
                var front=level.getBlockState(ORIGIN.north());
                var up=level.getBlockState(ORIGIN.above());
                boolean valid=Files.exists(root.resolve("done")) && after.get("pos").equals(List.of(0,0,0))
                    && (int)after.get("fuel")==30 && after.get("facing").equals("north")
                    && after.get("inventory").equals(List.of(Map.of("slot",1,"name","minecraft:raw_iron","count",1)))
                    && ((List<?>)after.get("entities")).isEmpty()
                    && (count>2 ? front.isAir() && up.is(Blocks.IRON_ORE) : up.isAir() && front.is(Blocks.IRON_ORE));
""" + src[end:]


def payload():
    data = dict(files())
    data["goal.txt"] = GOAL.encode()
    return data


def prepare(base,n):
    (base / "Onboard.java").write_text(source())
    (base / "fixture.json").write_text(json.dumps(fixture(n), indent=2)+"\n")
    disk = payload()
    write(disk, base / "world/computercraft/disk/42")
    (base / "payload.json").write_text(json.dumps(manifest(disk.items()), indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("count", type=int, choices=(2,3))
    args = parser.parse_args()
    prepare(args.base,args.count)
