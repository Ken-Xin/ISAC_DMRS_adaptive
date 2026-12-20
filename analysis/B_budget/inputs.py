"""Load calibration and held-out recordings without mixing trial labels into fitting."""

from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
from scipy.io import loadmat

DEFAULT = Path(__file__).resolve().parents[2] / "results/ISAC-R-13/B-budget-20261217-2203"


def recording(root, v, r, d, rb):
    fn = f"v{v}_r{r}_d{d}.mat"
    file = root / f"rb{rb}_d{d}" / fn
    # The 12/17 archive stored a subset of calibration MATs separately.
    if not file.exists() and root.name == DEFAULT.name and r <= 3 and rb == 40:
        legacy = root.parent / "B-mono-first-20261217-2023"
        old = (legacy / "d2" if d == 2 else legacy) / fn
        if old.exists():
            return old
    return file


def data(root, cache, v, roads, dmrs=2, rb=40):
    learn = (1, 2, 3)
    assert set(roads) <= {7, 8, 9}
    bank = cache / f"bank{rb}_{dmrs}"
    bank.mkdir(exist_ok=True, parents=True)

    def read(v, r, d):
        x = loadmat(recording(root, v, r, d, rb), squeeze_me=True)
        assert x["speed"] == v and x["road"] == r and x["dmrs"] == d and x["err"].max() < 1e-8
        assert x.get("rb", 40) == rb and x["nPos"] == (12 if r <= 3 else 32)
        assert np.isclose(
            x["noiseW"], 1.380649e-23 * 290 * 360000 * rb * 10**0.7, rtol=1e-8, atol=0
        )
        x["X"] = x["X"].transpose(4, 3, 2, 1, 0) * 1e6
        x["Y"] = x["Y"].transpose(5, 4, 3, 2, 1, 0) * 1e6
        return x

    src = [read(v, r, dmrs) for r in learn]
    obs = [read(v, r, dmrs) for r in roads]

    def background(slc):
        return np.concatenate([r["X"][:, slc] for r in src], axis=1)

    train = background(slice(12, 36))
    dev0 = background(slice(0, 12))
    cal = background(slice(36, 69))

    def samples_for(q):
        return np.concatenate(
            [r["X"][:, : r["nPos"]] if q == 0 else r["Y"][:, q - 1] for r in obs], axis=1
        )

    data = np.concatenate([dev0, cal] + [samples_for(q) for q in (0, 1, 2)], axis=1)
    dev = len(dev0[0])
    nc = len(cal[0])
    start = dev + nc
    rs = np.concatenate([np.full(r["nPos"], r["road"]) for r in obs])
    seed = np.concatenate([r["seeds"][: r["nPos"]] for r in obs])
    truth = np.concatenate([r["truth"] for r in obs])
    static = truth.copy()
    static[:, 3] = 0.0
    truth = np.concatenate([np.full_like(truth, np.nan), truth, static])
    seeds = np.concatenate([r["seeds"] for r in src] + [seed])
    assert len(set(seeds)) == len(seeds)
    out = {}
    r = src[0]
    for j, k in enumerate(("P", "D", "B")):
        n = r["nP"] + (r["nD"] if k == "D" else 0)
        code = ["PA", "DA", "PB"][j]
        out[k] = NS(
            bank=bank,
            train=train[j],
            obs=data[j],
            link="AB" if j == 2 else "AA",
            v=v / 3.6,
            fb=r["FD" if j == 1 else "FA"],
            comp=r[code],
            f=r["freq"][:n],
            t0=r["time"][:n],
            counts=r["ND" if j == 1 else "NA"],
        )
    return NS(
        ch=out,
        dev=dev,
        nc=nc,
        start=start,
        n=len(seed),
        speed=v,
        truth=truth,
        seed=seed,
        road=rs,
        learn=learn,
        test=True,
        dmrs=dmrs,
    )
