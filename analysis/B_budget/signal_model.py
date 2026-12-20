"""Point-target templates and continuous local fitting."""

from copy import copy
from types import SimpleNamespace as NS

import numpy as np

C = 299792458.0
FC = 5.9e9
L = C / FC
J = 2j * np.pi


def grid(xs=np.arange(45, 100, 2.0), ys=np.arange(-5, 5.1, 1.0), us=np.arange(-2.5, 2.51, 0.5)):
    return np.stack(np.meshgrid(xs, ys, us, indexing="ij"), axis=-1).reshape(-1, 3)


def geometry(x, y, u, v, link, z=1.5):
    b = 40.0 if link == "AB" else 0.0
    r1 = np.sqrt(x * x + y * y + (z - 1.6) ** 2)
    r2 = np.sqrt((x - b) ** 2 + y * y + (z - 1.6) ** 2)
    return r1 + r2 - b, y / r2, (v - u) * (x / r1 + (x - b) / r2) / L


def basis(n, k):
    return np.linalg.qr(np.polynomial.legendre.legvander(np.linspace(-1, 1, n), min(k, n) - 1))[0]


def samples(d, n, k=6, idx=None, rx=None):
    if idx is None:
        idx = np.arange(n)
    if rx is None:
        rx = np.arange(4)
    b = basis(len(idx), k)

    def pack(a):
        a = a[:, idx][:, :, rx, :]
        h = (b.T @ a.astype(complex).reshape(len(a), len(idx), -1)).reshape(len(a), -1)
        return h

    return pack(d.train), pack(d.obs), b, idx, rx


def track(d, g, b, idx, rx):
    """Physical template for DD/angle over a moving receiver trajectory, narrow subbands."""
    x, y, u = g.T
    base = 40.0 if d.link == "AB" else 0.0
    # Rotate each pilot to a common slot epoch; use exact projection at window centre.
    v = d.v
    t0 = d.t0.mean()
    t = idx * 0.0005 + t0
    mid = t.mean()
    ell, ang, dop = geometry(x + (u - v) * mid, y, u, v, d.link)
    delays = ell[:, None] - dop[:, None] * L * (d.t0 - t0)
    resp = np.exp((-J / C) * (d.f[None, :] * delays - dop[:, None] * C * (d.t0 - t0)))
    freq = (d.comp @ resp.T).T
    # Per-antenna, per-slot path and path loss. The phase at the common reference is arbitrary.
    offset = (rx - 1.5) * 0.5 * L
    along = x[:, None] + (u - v)[:, None] * t
    r1 = np.sqrt(along**2 + y[:, None] ** 2 + 0.01)
    r2 = np.sqrt((along[:, :, None] - base) ** 2 + (y[:, None, None] - offset) ** 2 + 0.01)
    path = r1[:, :, None] + r2 - base
    delta = path - ell[:, None, None]
    # Subtract f_D at the ego velocity, with separate centre and frequency terms.
    rate = delta + 2 * v * (t[None, :, None] - t0)
    carrier = np.exp((-J / L) * rate) / (r1[:, :, None] * r2)
    # Small in-band motion correction via first-order Taylor expansion in residual delay.
    a0 = b.T @ carrier
    a1 = b.T @ (carrier * rate)
    a2 = b.T @ (carrier * rate**2)
    w = (-J / C) * d.fb
    return (
        (a0[:, :, :, None] + a1[:, :, :, None] * w + 0.5 * a2[:, :, :, None] * w * w)
        * freq[:, None, None, :]
    ).reshape(len(x), -1)


G = grid(ys=np.arange(-5, 5.01, 0.5))


# Use 4 quadrature points per subband for fast intrabin response; all REs still contribute.
def reduced(d):
    if d.link == "AB":
        return d
    q = copy(d)
    comp = d.comp.tocoo()
    col = comp.col
    fine = ((d.f[col] + 7.2e6) // (90e3)).astype(int)
    # Average over symbol times after compensating bulk Doppler. A residual
    # within a slot mainly becomes a common factor in the matched filter.
    ix, inv = np.unique(fine, return_inverse=True)
    q.f = np.bincount(inv, d.f[col]) / np.bincount(inv)
    q.t0 = np.full(len(ix), d.t0.mean())
    from scipy.sparse import csr_matrix

    vals = comp.data * np.exp(J * (2 * d.v / C) * (FC + d.f[col]) * (d.t0[col] - q.t0[0]))
    q.comp = csr_matrix((vals, (comp.row, inv)), shape=(16, len(ix)))
    return q


class Proj:
    def __init__(self, d, args, W, y):
        self.args = args
        self.d = reduced(d)
        self.W = W
        self.obs = W(y)
        self.energy = np.sum(abs(self.obs) ** 2, axis=1)

    def dictionary(self, theta):
        a = self.W(track(self.d, theta, *self.args))
        return a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-14)

    def scan(self, g=G):
        # Exact space/time dictionary even at the coarse stage.
        s = np.empty((len(self.obs), len(g)))
        for j in range(0, len(g), 1024):
            sl = slice(j, j + 1024)
            a = self.dictionary(g[sl])
            s[:, sl] = abs(self.obs @ a.conj().T) ** 2
        return s


def refine(fits, x0, weights=None, loops=6):
    # Eliminate one free complex gain per receiver. Estimate x, y and u
    # with damped Gauss-Newton updates and a monotone line search.
    if weights is None:
        weights = [1.0] * len(fits)
    x = x0.copy()
    n = len(x)
    lo = np.maximum([44.0, -5.0, -2.5], x0 - [2.0, 2.0, 0.5])
    hi = np.minimum([100.0, 5.0, 2.5], x0 + [2.0, 2.0, 0.5])
    delta = np.array([0.01, 0.008, 0.004])

    def calc(theta, deriv=False):
        score = np.zeros(n)
        H = np.zeros((n, 3, 3))
        rhs = np.zeros((n, 3))
        for f, w in zip(fits, weights):
            if deriv:
                tt = (
                    theta[None, :, :] + np.vstack([np.zeros(3), np.diag(delta)])[:, None, :]
                ).reshape(-1, 3)
                arr = f.dictionary(tt).reshape(4, n, -1)
                a = arr[0]
            else:
                a = f.dictionary(theta)
            gain = np.sum(a.conj() * f.obs, axis=1)
            score += w * abs(gain) ** 2
            if not deriv:
                continue
            residual = f.obs - a * gain[:, None]
            grad = (arr[1:] - a[None, :, :]) / delta[:, None, None]
            grad -= a[None, :, :] * np.sum(a[None, :, :].conj() * grad, axis=2, keepdims=True)
            Jt = grad.transpose(1, 0, 2) * gain[:, None, None]
            H += w * (Jt.conj() @ Jt.transpose(0, 2, 1)).real
            rhs += w * np.sum(Jt.conj() * residual[:, None, :], axis=2).real
        if not deriv:
            return score
        return score, H, rhs

    for it in range(loops):
        s, H, rhs = calc(x, True)
        H += np.eye(3)[None, :, :] * (1e-8 + 1e-5 * np.trace(H, axis1=1, axis2=2))[:, None, None]
        step = np.linalg.solve(H, rhs[:, :, None])[:, :, 0]
        step = np.clip(step, [-0.8, -0.65, -0.22], [0.8, 0.65, 0.22])
        best = x.copy()
        val = s.copy()
        for rate in (1.0, 0.35):
            candidate = np.clip(x + rate * step, lo, hi)
            score = calc(candidate)
            improve = score > val
            best[improve] = candidate[improve]
            val[improve] = score[improve]
            if np.all(val > s):
                break
        x = best
    return x, calc(x)


def features(fits, weights=None, loops=5, coarse=None):
    if weights is None:
        weights = [1.0] * len(fits)
    s = sum(w * f.scan() for f, w in zip(fits, weights)) if coarse is None else coarse
    x0 = G[s.argmax(1)]
    z, p = refine(fits, x0, weights, loops)
    E = sum(w * f.energy for f, w in zip(fits, weights))
    return NS(x0=x0, z=z, p=p, E=E, raw=s.max(1), frac=p / E, s=s)
