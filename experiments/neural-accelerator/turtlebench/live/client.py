"""Local file protocol for a disposable Minecraft Fabric GameTest instance."""
import fcntl
import json
import sys
import time
import uuid
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "deps" / "bench-live"
_session = None
POLL_SECONDS = 0.025


def _request(kind, episode, timeout=200):
    msg = dict(episode, kind=kind, nonce=uuid.uuid4().hex)
    msg.setdefault("id", kind)
    msg.setdefault("commands", [])
    if len(msg["commands"]) > 64:
        raise ValueError("At most 64 actions per request")
    deadline = time.monotonic() + max(timeout, 600)
    with (BASE / "client.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        while not (BASE / "ready").exists():
            if time.monotonic() > deadline:
                raise TimeoutError("No GameTest ready file. See deps/bench-live/run.log")
            time.sleep(0.1)
        req, rep = BASE / "request.json", BASE / "response.json"
        if req.exists() or rep.exists():
            raise RuntimeError("Pending request/response. Check the GameTest runtime first.")
        tmp = BASE / "request.part"
        tmp.write_text(json.dumps(msg))
        tmp.replace(req)
        deadline = time.monotonic() + timeout
        while not rep.exists():
            if time.monotonic() > deadline:
                raise TimeoutError("GameTest did not reply. See deps/bench-live/run.log")
            time.sleep(POLL_SECONDS)
        result = json.loads(rep.read_text())
        if result["nonce"] != msg["nonce"]:
            raise RuntimeError("Mismatched request")
        rep.unlink()
    if "error" in result:
        raise RuntimeError(result["error"])
    return result


def run(episode):
    """Reset and execute a list of primitive commands in order."""
    global _session
    response = _request("run", episode)
    _session = response["session"]
    return response


def reset(episode):
    """Boot a fresh turtle and read the initial state without taking any action."""
    return run(dict(episode, commands=[]))


def step(command, session=None):
    """Execute one primitive on the current turtle and return raw observations."""
    active = session if session is not None else _session
    if active is None:
        raise ValueError("Call reset() first or pass session=...")
    return _request("step", {"commands": [command], "session": active})


def stop():
    """Finish the disposable GameTest after all evaluations."""
    return _request("stop", {})


def finish(session, stopped, ticks=1):
    """Close a live session with an independent, passive Java observation."""
    return _request("finish", dict(session=session, stopped=stopped, ticks=ticks))


if __name__ == "__main__":
    if sys.argv[1:] == ["--stop"]:
        print(stop())
    elif len(sys.argv) == 3:
        episodes = json.loads(Path(sys.argv[1]).read_text())
        with Path(sys.argv[2]).open("w") as output:
            for ep in episodes:
                result = run(ep)
                output.write(json.dumps(result, separators=(",", ":")) + "\n")
                output.flush()
                print(ep["id"], result["elapsed_ms"], "ms", [r["ok"] for r in result["steps"]], flush=True)
    else:
        raise SystemExit("client.py EPISODES.json OUTPUT.jsonl | --stop")
