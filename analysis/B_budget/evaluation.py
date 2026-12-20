"""Apply the selected branch, calibrate on background drives, then score."""

import numpy as np
import pandas as pd
from control import ACTIONS, OBS


def decide(f, codes):
    """Each row uses one branch's point and confidence, no best-of-scores decision."""
    plans = {"-": None, "A": ("A", 8, 0, 0, 0), "O": ("O", 8, 0, 0, 0), "L": ("L", 16, 0, 0, 0)}
    for action, (dmrs, rb, ms, off, _) in ACTIONS.items():
        tag = action + "s"
        plans[tag] = (tag, off + ms, rb, dmrs, off)
    tags = np.asarray(codes)
    assert set(tags) <= set(plans)
    out = pd.DataFrame(
        dict(
            branch=tags,
            request=False,
            fast=False,
            ms=8,
            bms=0,
            rb=0,
            post=0,
            offset=0,
            score=-1e6,
            x=0.0,
            y=0.0,
            u=0.0,
        )
    )
    for k in np.unique(tags):
        if k == "-":
            continue
        key, ms, rb, d, off = plans[k]
        sel = tags == k
        out.loc[sel, ["ms", "bms", "rb", "post", "offset"]] = [
            ms,
            ms - off if rb else 0,
            rb,
            d,
            off,
        ]
        out.loc[sel, ["score", "x", "y", "u"]] = f.loc[sel, [key + s for s in "qxyu"]].to_numpy()
    out["request"] = out.rb > 0
    out["fast"] = (out.ms == 8) & (tags != "-")
    return out


def evaluate(a, r, name, floor=6.0):
    nc = a.nc
    dev = a.dev
    # One peak per drive, one threshold for the whole decision policy.
    assert len(r) == a.start + 3 * a.n
    threshold = max(floor, r.score.iloc[dev : dev + nc].max())
    d = r.iloc[a.start :].copy().reset_index(drop=True)
    d["alarm"] = d.score > threshold
    d["name"] = name
    d["speed"] = a.speed
    d["dmrs"] = a.dmrs
    d["threshold"] = threshold
    d["kind"] = np.repeat(["empty", "walk", "stop"], a.n)
    d["road"] = np.tile(a.road, 3)
    d["seed"] = np.tile(a.seed, 3)
    d[["X", "Y", "Z", "U"]] = a.truth
    # Same mid-window 2D and speed accuracy as the prior study.
    d["lateral"] = abs(d.y - d.Y)
    d["xy"] = np.hypot(d.x - d.X + (d.u - d.U) * d.ms * 0.0005, d.lateral)
    d["dv"] = abs(d.u - d.U)
    d["joint"] = d.alarm & (d.xy <= 2) & (d.dv <= 0.5)
    d["success"] = d.joint & (d.lateral < 0.375)
    d["state"] = d.success & ((abs(d.u) >= 0.25) == (abs(d.U) >= 0.25))
    return d


def score(a, f, codes, name):
    t = evaluate(a, decide(f, codes), name)
    t["slots"] = t.bms * 2
    t["RBslots"] = t.rb * t.slots
    t["extraRE"] = t.slots * np.select(
        [t.rb == 20, t.post == 3, t.post == 4], [60, 180, 420], default=0
    )
    if name == "reserve":
        t["request_at_ms"] = np.where(t.request, t.offset - 2, 0)
        t["end_with_return"] = t.ms + t.request.astype(int)
        assert t.end_with_return.max() <= 16
    else:
        for k in OBS + ["gap"]:
            t[k] = f[k].to_numpy()[a.start :]
    return t


def totals(u, group=("speed", "name")):
    out = []
    for k, w in u.groupby(list(group), sort=False):
        row = dict(zip(group, k))
        row.update(
            n=len(w) // 3,
            req=100 * w.request.mean(),
            ms=w.ms.mean(),
            Bslots=w.slots.mean(),
            RBslots=w.RBslots.mean(),
            pilot_extra=w.extraRE.mean(),
            threshold=w.threshold.iloc[0],
        )
        for kind, x in w.groupby("kind"):
            row[kind + "_B"] = x.request.sum()
            row[kind + "_slots"] = x.slots.mean()
            row[kind + "_ms"] = x.ms.mean()
            if kind == "empty":
                row["FA"] = x.alarm.sum()
            else:
                row[kind] = x.success.sum()
                row[kind + "_pct"] = x.success.mean() * 100
                row[kind + "_alarm"] = x.alarm.sum()
                row[kind + "_joint"] = x.joint.sum()
                row[kind + "_lat90"] = x.loc[x.alarm, "lateral"].quantile(0.9)
                for key, idx in [("slow", abs(x.U) < 0.6), ("brisk", abs(x.U) >= 0.6)]:
                    if kind == "walk":
                        row[key] = x.success[idx].sum()
                        row[key + "_n"] = idx.sum()
        out.append(row)
    return pd.DataFrame(out)


def resources(u):
    rows = []
    for name, d in u.groupby("name", sort=False):
        # Benchmark traffic: one TB in every scheduled slot regardless of sensing.
        # After a short request the transmitter returns to its initial configuration.
        loss = np.where(
            d.dmrs == 3,
            32 * 512,
            d.slots
            * np.select([d.rb == 20, d.post == 3, d.post == 4], [12552 - 5504, 512, 1024], 0),
        )
        row = dict(
            name=name,
            avg_TBS_32slot=(32 * 12552 - loss).mean(),
            avg_loss_bits=loss.mean(),
            loss_pct=100 * loss.mean() / (32 * 12552),
            mean_reply_RBslots=d.RBslots.mean(),
            n_req=sum(d.request),
            N=len(d),
            A8=sum(d.branch == "A"),
            clear=sum(d.branch == "O"),
            A16=sum(d.branch == "L"),
            reject=sum(d.branch == "-"),
        )
        for sel, r in d[d.request].groupby(["rb", "post", "slots"]):
            k = "rb%g_d%g_slots%g" % sel
            row[k] = len(r)

        rows.append(row)
    return pd.DataFrame(rows)


def summary(u):
    m = totals(u).merge(resources(u), on="name")
    if "end_with_return" in u:
        m["avg_with_return"] = m.name.map(u.groupby("name").end_with_return.mean())
    m["success_pct"] = (m.walk + m.stop) * 100 / (2 * m.n)
    m["request_end_ms"] = m.name.map(u[u.request].groupby("name").ms.mean())
    return m


def allocation(u):
    by = {
        k: u[u.name == k].sort_values(["road", "kind", "seed"]).reset_index(drop=True)
        for k in ["normal", "short", "long"]
    }
    s, t, g = [by[k] for k in ["short", "long", "normal"]]
    assert np.all(s.request == g.request) and np.all(t.request == g.request)
    assert np.all(t.seed == s.seed) and np.all(t.seed == g.seed)
    cap = max(z.threshold.max() for z in by.values())
    sel = g.request.to_numpy()
    m = (g.branch == "lights").sum()

    def correct(w):
        return np.where(
            w.kind == "empty",
            w.score > cap,
            (w.score > cap) & (w.lateral < 0.375) & (w.xy <= 2) & (w.dv <= 0.5),
        ).astype(int)

    light, full, used = [correct(z) for z in [s, t, g]]
    assert np.array_equal(used, np.where(g.branch == "lights", light, full))
    rows = []

    def summarize_alloc(label, metric):
        d = {"method": label, "requests": sum(sel), "light": m, "gate": cap}
        for kind in ["stop", "walk", "empty"]:
            d[kind] = sum(metric[g.kind == kind])
        rows.append(d)

    summarize_alloc("normal", used)
    summarize_alloc("random_expected", full + (light - full) * (m / sum(sel)))
    # Oracle only for the quota size, never for which candidate merits resources.
    for k, sort in [
        ("range_rank", g.Ax),
        ("score_rank", -g.Aq),
        ("sx_rank", g.sx),
        ("sy_rank", g.sy),
    ]:
        order = np.argsort(np.where(sel, sort, np.inf), kind="stable")[:m]
        mix = full.copy()
        mix[order] = light[order]
        summarize_alloc(k, mix)
    return pd.DataFrame(rows)
