"""Fit a distributed guardrail and suppress residual geometry errors."""

from copy import copy
from types import SimpleNamespace as NS

import numpy as np
from scipy.linalg import eigh, solve
from signal_model import (
    FC,
    C,
    G,
    J,
    L,
    Proj,
    basis,
    geometry,
    reduced,
    refine,
    samples,
    track,
)


def curve(d, times):
    # Delay-dependent response per OFDM symbol. Carrier phase handled separately.
    step = 0.05
    knots = np.arange(-4, 148, step)
    lookup = []
    for t in times:
        ix = d.t0 == t
        h = d.comp[:, ix]
        lookup.append((h @ np.exp((-J / C) * np.outer(d.f[ix], knots))).T)
    return np.array(lookup), step


def line_response(d, xyz, b, idx, rx, table):
    # Integrate a subcarrier response for every pilot symbol / antenna / slot.
    # Use linear interpolation only for the slow baseband phase versus delay.
    x, y, z = xyz.T
    offset = (rx - 1.5) * L / 2
    x = x[:, None] - d.v * idx[None, :] * 0.0005
    b0 = 40.0 if d.link == "AB" else 0.0
    refs, step = table
    iy = (y[:, None, None] - offset[None, None, :]) ** 2
    h = (z[:, None] - 1.6) ** 2
    resp = np.zeros((len(x), len(idx), len(rx), 16), complex)
    for kt, tt in enumerate(np.unique(d.t0)):
        dx = x - d.v * tt
        r1 = np.sqrt(dx**2 + y[:, None] ** 2 + h)
        r2 = np.sqrt((dx[:, :, None] - b0) ** 2 + iy + h[:, :, None])
        path = r1[:, :, None] + r2 - b0
        point = (path + 4) / step
        low = point.astype(int)
        w = point - low
        f = refs[kt, low] * (1 - w[:, :, :, None]) + refs[kt, low + 1] * w[:, :, :, None]
        resp += f * (np.exp(-J * path / L) / (r1[:, :, None] * r2))[:, :, :, None]
    resp *= np.exp((-J * 2 * d.v / C) * np.outer(idx * 0.0005, d.fb + FC))[None, :, None, :]
    return (b.T @ resp.reshape(len(x), len(idx), -1)).reshape(len(x), -1)


def bank(d, ms=16, k=4, dy=0.05, slope=0.0, height=0.60, rangeX=(30.0, 66.0), cache=True):
    key = f"cov_{d.link}_{len(d.f)}_{round(d.v * 3.6)}_{ms}_{k}_{dy}_{slope}_{height}_{rangeX[0]}_{rangeX[1]}.npz"
    file = d.bank / key
    if file.exists() and cache:
        data = np.load(file)
        return data["Y"], data["sig"], data["V"]
    b = basis(2 * ms, k)
    table = curve(d, np.unique(d.t0))
    xs = np.arange(rangeX[0] + 0.15, rangeX[1], 0.30)
    ys = np.round(np.arange(2.4, 4.401, dy), 5)
    sig = []
    vec = []
    for y in ys:
        pts = np.stack([xs, y + slope * (xs - 48), xs * 0 + height], axis=1)
        mat = line_response(d, pts, b, np.arange(2 * ms), np.arange(4), table)
        ev, U = eigh(mat @ mat.conj().T, subset_by_index=[len(xs) - 24, len(xs) - 1])
        s = np.sqrt(np.maximum(1e-19, ev[::-1]))
        V = (U[:, ::-1].conj().T @ mat) / s[:, None]
        sig.append(s)
        vec.append(V)
    sig = np.array(sig)
    vec = np.array(vec)
    np.savez(file, Y=ys, sig=sig, V=vec)
    return ys, sig, vec


def transform(v, e, reg):
    wt = 1 - np.sqrt(reg / (e**2 / e[0] ** 2 + reg))
    return lambda a: a - ((a @ v.conj().T) * wt) @ v


def profile(d, ms=16, k=4, dy=0.05, reg=1e-7, slope=0.0, height=0.6, rangeX=(30.0, 66.0)):
    ys, s, V = bank(d, ms, k, dy, slope, height, rangeX)
    tr, y, b, idx, rx = samples(d, ms * 2, k)
    args = b, idx, rx
    scores = []
    for j in range(len(ys)):
        w = transform(V[j], s[j], reg)
        scores.append(np.sum(abs(w(y)) ** 2, axis=1))
    costs = np.array(scores).T
    j = costs.argmin(1)
    return NS(Y=ys, s=s, V=V, cost=costs, j=j, y=y, d=d, args=args, reg=reg)


def route_fit(prof, j=None):
    if j is None:
        j = prof.j
    y = prof.y

    def W(a):
        out = np.empty_like(a)
        assert not len(a) % len(j)
        # refine evaluates vectorized finite differences per record
        n = len(a) // len(j)
        indices = np.tile(j, n)
        for key in np.unique(j):
            selected = indices == key
            out[selected] = transform(prof.V[key], prof.s[key], prof.reg)(a[selected])
        return out

    return Proj(prof.d, prof.args, W, y)


def full_scan(prof, j=None, g=G):
    # Reuse a common physical template, then project only the relevant subspaces.
    if j is None:
        j = prof.j
    f = route_fit(prof, j)
    s = np.zeros((len(j), len(g)))
    a = np.vstack([track(f.d, g[l : l + 1024], *f.args) for l in range(0, len(g), 1024)])
    aa = np.sum(abs(a) ** 2, axis=1)
    for key in np.unique(j):
        ids = j == key
        v = prof.V[key]
        e = prof.s[key]
        frac = 1 - prof.reg / (e**2 / e[0] ** 2 + prof.reg)
        denom = aa - abs(a @ v.conj().T) ** 2 @ frac
        data = transform(v, e, prof.reg)(f.obs[ids])
        s[ids] = abs(data @ a.conj().T) ** 2 / np.maximum(1e-15, denom)
    return f, s


def plane(d, ms=16, k=4, dy=0.02, reg=1e-7, slopes=(-0.016, -0.008, 0.0, 0.008, 0.016)):
    parts = [profile(d, ms, k, dy, reg, slope=s) for s in slopes]
    h = copy(parts[0])
    h.Y = np.concatenate([p.Y for p in parts])
    h.S = np.repeat(slopes, len(parts[0].Y))
    h.V = np.concatenate([p.V for p in parts])
    h.s = np.concatenate([p.s for p in parts])
    h.cost = np.concatenate([p.cost for p in parts], axis=1)
    h.j = h.cost.argmin(1)
    return h


def update(h, z):
    # Residual after the best complex target amplitude at location z,
    # for all candidate lateral offsets of the line.
    x = h.y
    a = track(reduced(h.d), z, *h.args)
    raw = np.sum(a.conj() * x, axis=1)
    den = np.sum(abs(a) ** 2, axis=1)
    cost = h.cost.copy()
    for j, v in enumerate(h.V):
        ev = h.s[j]
        rho = 1 - h.reg / (ev**2 / ev[0] ** 2 + h.reg)
        b = a @ v.conj().T
        w = b.conj() * rho
        power = abs(raw - np.sum(w * (x @ v.conj().T), axis=1)) ** 2 / np.maximum(
            1e-16, den - np.sum(w * b, axis=1).real
        )
        cost[:, j] -= power
    return cost


def alternate(h, initial=None, it=3, loops=4):
    # One layout index per record, without exchanging information among records.
    j = h.j.copy() if initial is None else initial.copy()
    f, s = full_scan(h, j)
    x0 = G[s.argmax(1)]
    z = x0.copy()
    for i in range(it + 1):
        f = route_fit(h, j)
        z, p = refine([f], z, loops=loops)
        if i == it:
            break
        resid = update(h, z)
        j = resid.argmin(1)
    before = h.cost.min(1)
    increase = np.maximum(1e-12, before - f.energy + p)
    return NS(
        j=j,
        x0=x0,
        z=z,
        E=f.energy,
        p=p,
        frac=p / f.energy,
        gain=increase,
        fracgain=increase / before,
        background=before,
    )


def variations(h, j, table):
    # Reference each scatterer's phase to the array centre in the middle slot.
    # Its complex reflectivity is a nuisance parameter. Derivatives should
    # describe changes to the response shape, not arbitrary changes of phase.
    x = np.arange(30.15, 66.0, 0.3)
    mid = h.args[1].mean() * 0.0005 + h.d.t0.mean()

    def mat(dy=0.0, dm=0.0, dh=0.0):
        y = h.Y[j] + dy + (h.S[j] + dm) * (x - 48)
        z = 0.60 + dh
        points = np.stack([x, y, x * 0 + z], axis=1)
        ell, _, _ = geometry(x - h.d.v * mid, y, 0, h.d.v, h.d.link, z)
        return line_response(h.d, points, *h.args, table) * np.exp(J * ell[:, None] / L)

    a = mat()
    e = 1e-3
    g = np.stack([(mat(dy=e) - a) / e, (mat(dm=e / 16) - a) / (e / 16), (mat(dh=e) - a) / e])
    return a, g


def jacobian(h, index):
    # Given the received waveform, infer the set of rail amplitudes that
    # explains it best. Linearize local geometry around that estimate.
    table = curve(h.d, np.unique(h.d.t0))
    jac = np.zeros((len(index), 3, h.y.shape[-1]), complex)
    for j in np.unique(index):
        sel = index == j
        a, delta = variations(h, j, table)
        eig = h.s[j]
        ridge = eig[0] ** 2 * h.reg
        cov = a @ a.conj().T + ridge * np.eye(len(a))
        beta = solve(cov, a @ h.y[sel].conj().T, assume_a="pos", check_finite=False).conj().T
        grad = np.einsum("ip,jpk->jik", beta, delta)
        W = transform(h.V[j], eig, h.reg)
        jac[sel] = W(grad.reshape(-1, a.shape[1])).reshape(3, sum(sel), -1).transpose(1, 0, 2)
    return jac


def cleanfit(h, r, Jac=None, scale=1.0):
    fit = route_fit(h, r.j)
    if Jac is None:
        Jac = jacobian(h, r.j)
    # Diagonal prior on remaining uncertainty in m, m/m and m.
    jac = Jac * np.array([0.015, 0.003, 0.09])[None, :, None] * scale
    gram = jac @ jac.conj().transpose(0, 2, 1)
    eig, V = np.linalg.eigh(gram)
    U = (V.conj().transpose(0, 2, 1) @ jac) / np.sqrt(np.maximum(1e-15, eig[:, :, None]))
    factors = 1 - 1 / np.sqrt(1 + np.maximum(0, eig) / 0.35)

    def correction(x):
        raw = x.reshape(-1, len(U), x.shape[1])
        co = np.einsum("bnk,njk->bnj", raw, U.conj()) * factors
        return (raw - np.einsum("bnj,njk->bnk", co, U)).reshape(x.shape)

    W = fit.W
    fit.W = lambda a: correction(W(a))
    fit.obs = correction(fit.obs)
    fit.energy = np.sum(abs(fit.obs) ** 2, axis=1)
    return fit, U, factors
