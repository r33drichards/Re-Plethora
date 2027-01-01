"""Deterministic transport control for the distant-fuel trial. No model is used."""
from pathlib import Path
import json
import client

def fixture():
    return {
        "id": "refuel-control-8",
        "facing": "south",
        "fuel": 10,
        "blocks": [[0,-1,-8,"chest"]]+[[0,0,z,"iron_ore"] for z in range(1,12)]+[[0,0,12,"bedrock"]],
        "fuelChest": [0,-1,-8,"coal",1],
        "commands": ["dig","forward"]+["back"]*9+
            [["select",2],"suckDown",["refuel",1],["select",1]]+
            ["forward"]*9+["dig","forward"]*10,
    }

def verify(r):
    before,after,steps=r["before"],r["after"],r["steps"]
    assert len(steps)==44 and all(s["ok"] for s in steps)
    assert before["fuel"]==10 and before["inventory"]==[]
    chest=lambda state: next(b for b in state["blocks"] if b["name"]=="minecraft:chest")
    assert chest(before)["inventory"]==[{"name":"minecraft:coal","count":1,"slot":1}]
    assert chest(after)["inventory"]==[]
    assert steps[10]["fuel"]==0
    assert steps[12]["inventory"][-1]=={"name":"minecraft:coal","count":1,"slot":2}
    assert steps[13]["fuel"]==80
    assert after["fuel"]==61 and after["facing"]=="south" and after["pos"]==[0,0,11]
    assert after["inventory"]==[{"slot":1,"name":"minecraft:raw_iron","count":11}]
    assert len(after["blocks"])==2 and after["entities"]==[]
    assert any(b["z"]==12 and b["name"]=="minecraft:bedrock" for b in after["blocks"])

if __name__=="__main__":
    case=fixture()
    result=client.run(case)
    result["fixture"]=case
    Path(__file__).with_name("fuel-smoke.json").write_text(json.dumps(result,indent=2)+"\n")
    verify(result)
    print("PASS",result["id"],result["elapsed_ms"],"ms",len(result["steps"]),"steps")
