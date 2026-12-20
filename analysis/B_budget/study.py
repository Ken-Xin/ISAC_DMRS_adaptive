"""Recreate the ISAC-R-13 slide tables from MATLAB recordings."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from control import ACTIONS, deadline, route
from evaluation import allocation, score, summary, totals
from fusion import segment
from inputs import DEFAULT, data, recording
from packets import decode, reply, request
from receive import bundle, compressed, local_features
from signal_model import samples


def packets(root, cache, a, codes):
    rows = []
    for act in ("l12", "four14", "four10"):
        d, rb, ms, off, bits = ACTIONS[act]
        b = data(root, cache, 60, (7, 8, 9), d, rb)
        assert np.array_equal(a.seed, b.seed)
        dd = segment(b.ch["B"], off)
        y = samples(dd, ms * 2, 4)[1]
        q = samples(compressed(dd, ms, bits), ms * 2, 4)[1]
        for i in np.flatnonzero(codes == act + "s"):
            if i < a.start:
                continue
            cmd = request(i, act)
            ans = reply(y[i], bits)
            assert np.allclose(decode(ans, bits), q[i])
            rows.append([i, act, off - 2, cmd.hex(), len(cmd), len(ans), off + ms + 1])
    return pd.DataFrame(
        rows, columns="row action request_ms command_hex cmd_bytes reply_bytes finish_ms".split()
    )


def save(out, key, u):
    u.to_csv(out / f"{key}_trials.csv.gz", index=False)
    m = summary(u)
    m.to_csv(out / f"{key}_summary.csv", index=False)
    print(key, flush=True)
    print(
        m[["name", "walk", "stop", "FA", "n_req", "success_pct", "request_end_ms"]]
        .round(2)
        .to_string(index=False),
        flush=True,
    )


def run(root, out, speed):
    # The 100 km/h follow-up calibrated each test road separately.
    groups = [(7, 8, 9)] if speed == 60 else [(7,), (8,), (9,)]
    actions = list(ACTIONS) if speed == 60 else ["light", "plus"]
    cache = out / "cache"
    files = {
        recording(root, speed, r, *ACTIONS[k][:2]) for k in actions for r in (1, 2, 3, 7, 8, 9)
    }
    for file in sorted(files):
        if not file.is_file():
            raise FileNotFoundError(f"{file} is missing. Run runBudgetStudy first.")
    trials = []
    for roads in groups:
        print("Processing", speed, "km/h, roads", roads, flush=True)
        a, f = bundle(root, cache, speed, roads, actions)
        tags = {
            "A16": np.repeat("L", len(f)),
            "always3late": np.repeat("pluss", len(f)),
            "long": route(f, "long"),
            "normal": route(f),
            "short": route(f, "short"),
        }
        if speed == 60:
            tags["spectrum"] = route(f, "spectrum")
        trials.extend(score(a, f, codes, name) for name, codes in tags.items())
        if speed == 60:
            codes = deadline(local_features(a, 6), f)
            timed = score(a, f, codes, "reserve")
            packets(root, cache, a, codes).to_csv(out / "test60_deadline4_packets.csv", index=False)
            save(out, "test60_deadline4", timed)
    u = pd.concat(trials, ignore_index=True)
    save(out, f"test{speed}", u)
    allocation(u).to_csv(out / f"test{speed}_matched.csv", index=False)
    totals(u, ("road", "name")).to_csv(out / f"test{speed}_roads.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT, help="MATLAB output folder")
    parser.add_argument("--output", type=Path, help="New directory for results and cache")
    parser.add_argument("--speed", type=int, choices=[60, 100], nargs="+", default=[60, 100])
    args = parser.parse_args()
    out = args.output or args.input / "analysis"
    if out.exists() and any(out.iterdir()):
        parser.error(
            f"Choose an empty --output folder to avoid stale caches or overwriting data: {out}"
        )
    for v in args.speed:
        run(args.input, out, v)
