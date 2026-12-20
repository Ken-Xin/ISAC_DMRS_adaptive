"""Estimate A, then compute the requested observation alternatives at B."""

from copy import copy

import numpy as np
import pandas as pd
from control import ACTIONS
from fusion import corrected_map, global_fit, nearest, record, segment, settings, stage
from inputs import data
from rail import alternate, cleanfit, jacobian, plane, route_fit
from signal_model import Proj, features, samples


def local_features(a, ms):
    """Fit A and compare the point-only residual with the rail model at 6 or 8 ms."""
    rec = {}
    stage(a, rec, "A", ms)
    if ms == 8:
        stage(a, rec, "L", 16)
    f = pd.DataFrame(rec)
    fit, p = uncertainty(a, f, ms)
    d = a.ch["D"]
    _, y, b, idx, rx = samples(d, 2 * ms, 4)
    z = features([Proj(d, (b, idx, rx), lambda x: x, y)], loops=6)
    floor = np.median((fit.energy - p)[: a.dev])
    scale = np.median((p / (fit.energy - p))[: a.dev])
    f[["Ox", "Oy", "Ou"]] = z.z
    f["Ores"] = 10 * np.log10((z.E - z.p) / floor)
    f["Oq"] = 10 * np.log10(z.p / (z.E - z.p) / scale)
    assert np.isfinite(f.values).all()
    return f


def uncertainty(a, df, ms):
    """Local curvature proxy after profiling out the complex gain, not a calibrated CI."""
    h = plane(a.ch["D"], ms, dy=0.02, reg=1e-6)
    j = nearest(h, df.Aline.to_numpy(), df.Aslope.to_numpy())
    fit = route_fit(h, j)
    z = df[["Ax", "Ay", "Au"]].to_numpy()
    t = fit.dictionary(z)
    D = np.array([0.01, 0.008, 0.004])
    g = np.stack(
        [(fit.dictionary(z + delta) - t) / step for delta, step in zip(np.diag(D), D)], axis=2
    )
    g -= t[:, :, None] * (g * t.conj()[:, :, None]).sum(1)[:, None, :]
    p = abs((fit.obs * t.conj()).sum(1)) ** 2
    scale = (fit.energy - p) / (t.shape[1] - 4) / (2 * np.maximum(p, 1e-12))
    H = (g.conj().transpose(0, 2, 1) @ g).real
    cov = np.linalg.inv(H + np.eye(3) * 1e-8) * scale[:, None, None]
    df[["sx", "sy", "su"]] = np.sqrt(cov.diagonal(axis1=1, axis2=2))
    df["gap"] = df.Aline + (df.Ax - 48) * df.Aslope - df.Ay
    df["power"] = 10 * np.log10((abs(h.y) ** 2).sum(1) / np.median(fit.energy[: a.dev]))
    return fit, p


def compressed(d, ms, bits):
    _, y, b, idx, _ = samples(d, 2 * ms, 4)
    peak = np.maximum(abs(y.real), abs(y.imag)).max(axis=1)
    step = (peak / (2 ** (bits - 1) - 1)).astype("float32").astype(float)[:, None]
    q = step * (np.rint(y.real / step) + 1j * np.rint(y.imag / step))
    dd = copy(d)
    dd.obs = (b @ q.reshape(len(y), 4, -1)).reshape(len(y), len(idx), 4, 16)
    assert np.allclose(samples(dd, 2 * ms, 4)[1], q)
    return dd


def retrieve(a, f, A, sa, b, act):
    d, _, ms, off, bits = ACTIONS[act]
    assert 8 <= off and off + ms <= 16 and np.array_equal(a.seed, b.seed)
    assert d == b.dmrs
    dd = segment(b.ch["B"], off)
    assert np.all(np.abs(dd.obs[:, : 2 * ms]).sum((1, 2, 3)) > 0)
    if bits:
        dd = compressed(dd, ms, bits)
    h = plane(dd, ms, dy=0.02, reg=1e-7)
    j = nearest(h, (f.Aline + f.Aslope * off * 0.001 * dd.v).to_numpy(), f.Aslope.to_numpy())
    r = alternate(h, initial=j, it=3)
    jac = jacobian(h, r.j)

    raw, U, fac = cleanfit(h, r, Jac=jac, scale=4.0)
    sb = corrected_map(h, r.j, raw, U, fac, off * 0.001)
    B = global_fit(raw, off * 0.001)
    rel = np.median(B.energy[: a.dev]) / np.median(A.energy[: a.dev])
    z = features([A, B], [rel * 0.25, 1], loops=6, coarse=sb + rel * 0.25 * sa)
    z.gain = z.p
    out = {}
    record(out, act + "s", z, a.dev, 0, a.speed)
    extra = pd.DataFrame(out)
    assert np.all(np.isfinite(extra.to_numpy()))
    return extra


def bundle(root, cache, v, roads, actions):
    a = data(root, cache, v, roads)
    f = local_features(a, 8)
    parts = [f]
    A, sa = settings(a, f)
    for act in actions:
        d, rb = ACTIONS[act][:2]
        b = a if (d, rb) == (2, 40) else data(root, cache, v, roads, d, rb)
        parts.append(retrieve(a, f, A, sa, b, act))
    return a, pd.concat(parts, axis=1)
