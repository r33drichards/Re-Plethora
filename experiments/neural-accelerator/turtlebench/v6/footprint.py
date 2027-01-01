"""Measure V6 disk use independently of host RAM, Minecraft mods and the Lua port.

Run `python -m turtlebench.v6.footprint` from neural-accelerator/. Optionally
pass --config followed by a real CC:Tweaked computercraft-server.toml path.
The calculations do not export, quantize or run a native policy.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import tomllib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WEIGHTS = HERE / "policy.npz"
# Observed in the 1.123.0 dedicated server and GameTest server configurations.
RECORDED_LIMITS = {"computer_space_limit": 1_000_000, "floppy_space_limit": 125_000}


def limits(config):
    if config is None:
        return RECORDED_LIMITS.copy()
    with config.open("rb") as stream:
        values = tomllib.load(stream)
    return {key: values[key] for key in RECORDED_LIMITS}


def tact():
    folder = ROOT / "floppy"
    files = ["tact.lua", "model/LICENSE", "model/manifest.lua", "model/gains.f32",
             "model/tokenizer.bin", "model/tact.safetensors"]
    sizes = {name: (folder / name).stat().st_size for name in files}
    with (folder / "model/tact.safetensors").open("rb") as stream:
        header = json.loads(stream.read(int.from_bytes(stream.read(8), "little")))

    def size(name):
        start, end = header[name]["data_offsets"]
        return end - start

    # floppy/tact.lua M:encode reads norm gains 0 and 2 in each shared-block
    # pass. Count original packed weights, F32 scales and original F16 gains
    # once, omitting the entire decoder, file headers and unused norm 1.
    encoder = {"emb", "emb.scale", "enc.final.g"}
    encoder.update(k for k in header if k.startswith("enc.block."))
    encoder.update(f"enc.norms.{i}.{j}.g" for i in range(6) for j in (0, 2))
    return dict(
        shipped_files_bytes=sizes,
        shipped_total_bytes=sum(sizes.values()),
        embedding_alone_bytes=size("emb"),
        encoder_tensor_bytes=sum(map(size, encoder)),
    )


def policy():
    import numpy as np

    digest = sha256(WEIGHTS.read_bytes()).hexdigest()
    manifest = HERE / "training.json"
    if manifest.exists() and json.loads(manifest.read_text())["checkpoint_sha256"] != digest:
        raise ValueError("The V6 checkpoint differs from training.json")
    with np.load(WEIGHTS, allow_pickle=False) as archive:
        arrays = {name: archive[name] for name in archive.files}

    def component(prefix):
        members = [a for k, a in arrays.items() if k.startswith(prefix)]
        if not members or any(a.dtype != np.float32 for a in members):
            raise ValueError(f"Expected float32 weights in {prefix}")
        return dict(parameters=sum(a.size for a in members), bytes=sum(a.nbytes for a in members))

    prior, controller = component("prior."), component("net.")
    auxiliary = component("net.pending.")
    other = {k: a.nbytes for k, a in arrays.items() if not k.startswith(("prior.", "net."))}
    required = {"mean", "center", "support", "actions"}
    if not required <= other.keys():
        raise ValueError("Missing V6 support or metadata")
    # Action names can live in the program. The auxiliary pending head has no
    # effect on the scores returned by Policy.logits. Keep support bit-packed.
    inference = (prior["bytes"] + controller["bytes"] - auxiliary["bytes"]
                 + sum(other[k] for k in ("mean", "center", "support")))

    # For a *fixed* goal, both 512-wide initial text products can be folded
    # off-turtle into existing bias vectors. Cache the separate 48-wide context
    # projection too. This changes the packaging and requires a parity test.
    width = arrays["mean"].size
    folded = sum(arrays[name][:, :width].nbytes
                 for name in ("prior.0.weight", "net.in_layer.weight"))
    context = arrays["net.context.weight"]
    one_goal = (inference - folded - other["mean"] - context.nbytes
                + context.shape[0] * context.itemsize)
    return dict(
        sha256=digest,
        npz_file_bytes=WEIGHTS.stat().st_size,
        all_array_bytes=sum(a.nbytes for a in arrays.values()),
        prior=prior,
        controller=controller,
        pending_head_included_in_controller=auxiliary,
        other_array_bytes=other,
        support_rows=arrays["support"].shape[0],
        inference_arrays_bytes=inference,
        fixed_goal_projected_arrays_bytes=one_goal,
    )


def measure(config=None):
    capacity, engine = limits(config), tact()
    result = dict(
        quotas_bytes=capacity,
        custom_trial_disk_bytes=8 * 1024**2,
        tact=engine,
        assumptions=[
            "Decimal limits for the turtle and ordinary floppy. The 8 MiB test disk was custom.",
            "Count file payloads only. Filesystem allocation, Java mods and memory use are separate.",
            "V6 NPZ is a host checkpoint. A Lua loader and numerical parity tests are still needed.",
            "Native estimates retain dense float32 heads and packed support, with no pending head.",
            "Encoder lower bound uses the existing packed tensor layout and original tokenizer.",
            "Fixed-goal estimate requires external precomputation for each new instruction.",
        ],
    )
    if not WEIGHTS.exists():
        return dict(result, policy=None, status="Awaiting v6/policy.npz")
    model = policy()
    native = model["inference_arrays_bytes"]
    encoder = engine["encoder_tensor_bytes"] + engine["shipped_files_bytes"]["model/tokenizer.bin"]
    sizes = dict(
        checkpoint_only=model["npz_file_bytes"],
        fixed_goal_projected_arrays_only=model["fixed_goal_projected_arrays_bytes"],
        dynamic_goal_policy_arrays_only=native,
        dynamic_goal_minimum_before_code=encoder + native,
        dynamic_goal_with_shipped_tact_before_policy_code=engine["shipped_total_bytes"] + native,
    )
    return dict(result, policy=model, layouts={
        name: dict(
            bytes=size,
            turtle_bytes_left=capacity["computer_space_limit"] - size,
            floppy_bytes_left=capacity["floppy_space_limit"] - size,
        )
        for name, size in sizes.items()
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, help="Read limits from a CC:Tweaked server TOML file")
    args = parser.parse_args()
    print(json.dumps(measure(args.config), indent=2))
