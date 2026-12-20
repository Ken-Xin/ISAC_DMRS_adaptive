"""Fuse A and B at a common reference time, fitting separate complex gains."""

from copy import copy
from types import SimpleNamespace as NS

import numpy as np
from rail import alternate, cleanfit, plane, route_fit
from signal_model import FC, C, G, J, track

SLOPES = (-0.016, -0.008, 0.0, 0.008, 0.016)


def segment(d, offset):
    if not offset:
        return d
    dd = copy(d)
    dt = offset * 0.001
    # Undo the known common derotation up to the new slot origin. Coordinates
    # are now relative to A at this instant, not at the start of the capture.
    phase = np.exp(J * 2 * d.v * dt * (FC + d.fb) / C)
    dd.obs = d.obs[:, 2 * offset :] * phase
    dd.train = d.train[:, 2 * offset :] * phase
    return dd


def record(df, name, r, n, offset, speed, h=None):
    x = r.z.copy()
    x[:, 0] += (speed / 3.6 - x[:, 2]) * offset * 0.001
    p = np.maximum(1e-13, r.gain)
    q = p / np.maximum(1e-10, r.E - r.p)
    df[name + "x"] = x[:, 0]
    df[name + "y"] = x[:, 1]
    df[name + "u"] = x[:, 2]
    df[name + "q"] = 10 * np.log10(q / np.median(q[:n]))
    df[name + "raw"] = 10 * np.log10(p / np.median(p[:n]))
    df[name + "res"] = 10 * np.log10((r.E - r.p) / np.median((r.E - r.p)[:n]))
    if h is not None:
        df[name + "line"] = h.Y[r.j] - h.S[r.j] * speed / 3.6 * offset * 0.001
        df[name + "slope"] = h.S[r.j]


def nearest(h, line, slope):
    return (
        (h.Y[None, :] - line[:, None]) ** 2 + 100 * (h.S[None, :] - slope[:, None]) ** 2
    ).argmin(1)


def stage(a, df, name, ms):
    h = plane(a.ch["D"], ms, dy=0.02, reg=1e-6, slopes=SLOPES)
    r = alternate(h)
    record(df, name, r, a.dev, 0, a.speed, h)


def corrected_map(h, j, f, U, fac, offset=0.0, grid=G):
    # Move hypotheses into the local time frame of the observed segment.
    theta = grid.copy()
    theta[:, 0] += (theta[:, 2] - f.d.v) * offset
    bank = np.vstack([track(f.d, theta[l : l + 1024], *f.args) for l in range(0, len(theta), 1024)])
    # The linear transform is W then C on row vectors. Apply the adjoint
    # C then W on the data to avoid storing a distinct dictionary per record.
    base = route_fit(h, j)
    raw_energy = np.sum(abs(bank) ** 2, axis=1)
    Cx = f.obs - np.einsum("nj,njk->nk", np.einsum("nk,njk->nj", f.obs, U.conj()) * fac, U)
    numerator = abs(base.W(Cx) @ bank.conj().T) ** 2
    denom = np.empty_like(numerator)
    adjustedU = (
        base.W(U.transpose(1, 0, 2).reshape(-1, U.shape[2]))
        .reshape(3, len(j), -1)
        .transpose(1, 0, 2)
    )
    for ix in np.unique(j):
        select = j == ix
        v = h.V[ix]
        e = h.s[ix]
        frac = 1 - h.reg / (e**2 / e[0] ** 2 + h.reg)
        denom[select] = raw_energy - abs(bank @ v.conj().T) ** 2 @ frac
    for q in range(3):
        pr = abs(adjustedU[:, q, :] @ bank.conj().T) ** 2
        denom -= pr * (2 * fac[:, q] - fac[:, q] ** 2)[:, None]
    return numerator / np.maximum(denom, 1e-15)


def global_fit(f, offset):
    result = copy(f)

    def dictionary(x):
        y = x.copy()
        y[:, 0] += (y[:, 2] - f.d.v) * offset
        return f.dictionary(y)

    result.dictionary = dictionary
    return result


def settings(a, f):
    """Prepare A's first 8 ms for fusion with any requested B window."""
    h = plane(a.ch["D"], 8, dy=0.02, reg=1e-6)
    j = nearest(h, f.Aline.to_numpy(), f.Aslope.to_numpy())
    fit, U, fac = cleanfit(h, NS(j=j))
    s = corrected_map(h, j, fit, U, fac)
    for q in (0, 1430, 5218):
        z = fit.dictionary(np.broadcast_to(G[q], (len(j), 3)))
        exact = np.abs(np.sum(fit.obs * z.conj(), axis=1)) ** 2
        assert np.allclose(s[:, q], exact, rtol=1e-5, atol=1e-5), np.max(abs(s[:, q] - exact))
    return fit, s
