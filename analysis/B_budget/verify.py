"""Check saved slide results or compare a new analysis against every reference row."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from control import route
from evaluation import allocation, summary, totals
from packets import request

REFERENCE = Path(__file__).resolve().parent / "reference"
EXPECTED = {
    "test60": {
        "A16": (94, 30, 3, 0),
        "always3late": (96, 72, 0, 288),
        "normal": (96, 92, 0, 107),
        "long": (96, 92, 0, 107),
    },
    "test60_deadline4": {"reserve": (96, 94, 0, 114)},
    "test100": {"normal": (94, 90, 0, 100)},
}


def compare(actual, expected):
    pd.testing.assert_frame_equal(
        actual, expected, check_dtype=False, check_like=True, rtol=1e-8, atol=1e-8
    )


def verify(root, key):
    filename = f"{key}_trials.csv.gz"
    u = pd.read_csv(root / filename)
    if root != REFERENCE:
        compare(u, pd.read_csv(REFERENCE / filename))
    assert not u.duplicated(["name", "kind", "seed"]).any()
    assert u.groupby(["name", "kind", "road"]).size().eq(32).all()
    assert u.ms.le(16).all() and u.request.eq(u.bms > 0).all()
    assert u.RBslots.eq(u.rb * u.bms * 2).all()
    assert u.alarm.eq(u.score > u.threshold).all()
    assert u.success.eq(u.alarm & (u.lateral < 0.375) & (u.dv <= 0.5) & (u.xy <= 2)).all()
    table = summary(u)
    compare(table, pd.read_csv(root / f"{key}_summary.csv"))
    for name, expected in EXPECTED[key].items():
        row = table.set_index("name").loc[name]
        assert row.N == 288 and row.n == 96
        assert tuple(row[["walk", "stop", "FA", "n_req"]]) == expected
    if key == "test60_deadline4":
        check_deadline(root, u)
    else:
        compare(allocation(u), pd.read_csv(root / f"{key}_matched.csv"))
        compare(totals(u, ("road", "name")), pd.read_csv(root / f"{key}_roads.csv"))
        for name in ("normal", "long", "short", "spectrum"):
            x = u[u.name == name]
            if len(x):
                np.testing.assert_array_equal(route(x, name), x.branch)
        if key == "test60":
            a = u[u.name == "normal"].set_index(["seed", "kind"])
            b = u[u.name == "long"].set_index(["seed", "kind"])
            assert a.success.equals(b.success) and (a.branch == "lights").sum() == 29
            assert round(a.loc[a.request, "ms"].mean(), 2) == 14.92
            assert not a.loc[a.road == 9, "request"].any()
    print(f"{key}: {len(u)} rows OK")


def check_deadline(root, u):
    t = u[u.request]
    assert t.offset.sub(t.request_at_ms).eq(2).all()
    assert t.ms.le(15).all() and t.end_with_return.eq(t.ms + 1).all()
    assert t.end_with_return.max() == 16
    assert t.branch.value_counts().to_dict() == {"l12s": 32, "four14s": 67, "four10s": 15}
    q = pd.read_csv(root / "test60_deadline4_packets.csv")
    assert len(q) == len(t) and q.reply_bytes.eq(772).all() and q.cmd_bytes.eq(8).all()
    # Packet IDs include the 36 development and 99 calibration records.
    assert sorted(q.row) == sorted(t.index + 135)
    for p in q.itertuples():
        trial = u.loc[p.row - 135]
        assert p.command_hex == request(p.row, p.action).hex()
        assert trial.branch == p.action + "s" and p.request_ms == trial.request_at_ms
        assert p.finish_ms == trial.end_with_return


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Verification requires Python assertions.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, default=REFERENCE)
    parser.add_argument("--speed", type=int, choices=[60, 100], nargs="+", default=[60, 100])
    args = parser.parse_args()
    for v in args.speed:
        verify(args.folder, f"test{v}")
        if v == 60:
            verify(args.folder, "test60_deadline4")
    prelim = pd.read_csv(REFERENCE / "preliminary.csv")
    assert prelim.groupby("name").stop_success.mean().to_dict() == {
        "A16rescan": 35,
        "K3": 92,
        "alwaysK": 93,
    }
