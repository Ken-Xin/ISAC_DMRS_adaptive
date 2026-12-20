"""Decide using only measurements available at the decision instant."""

import numpy as np

# DM-RS, RB, duration (ms), start (ms), bits per real or imaginary component
ACTIONS = {
    "light": (2, 40, 4, 8, 0),
    "plus": (3, 40, 8, 8, 0),
    "halfS": (3, 20, 4, 8, 0),
    "l12": (2, 40, 4, 8, 12),
    "four14": (4, 40, 7, 8, 12),
    "four10": (4, 40, 5, 10, 12),
}
OBS = ["Ax", "Ay", "Au", "Aq", "sx", "sy", "Ores", "Oq"]


def route(frame, mode="normal"):
    obs = frame[OBS]

    q = obs.Aq.to_numpy()
    u = abs(obs.Au.to_numpy())
    x = obs.Ax.to_numpy()
    sx, sy = obs.sx.to_numpy(), obs.sy.to_numpy()
    ratio = np.hypot(x, obs.Ay) / np.maximum(1.0, np.hypot(x - 40.0, obs.Ay))
    candidate = (q >= 3) | ((u <= 0.40) & (q >= 1.5))
    fast = (q >= 15) & (u >= 0.30)
    strong = fast & (sy <= 0.10)
    # A second local look is reserved for moving, well-separated Doppler.
    local = fast & ~strong & (u >= 0.60)
    light = (sx <= 0.30) & (ratio >= 3)

    if mode == "normal":
        command = np.where(light, "lights", "pluss")
    elif mode == "spectrum":
        command = np.where(light, "halfSs", "pluss")
    elif mode == "long":
        command = "pluss"
    elif mode == "short":
        command = "lights"
    else:
        raise ValueError(mode)
    code = np.select([strong, local, candidate], ["A", "L", command], default="-")
    return np.where(obs.Ores.to_numpy() <= 6, np.where(obs.Oq.to_numpy() >= 15, "O", "-"), code)


def deadline(early, full):
    """Commit B requests at 6 ms. Otherwise use the 8 ms decision."""
    first = route(early)
    second = route(full)
    late = np.where(np.isin(second, ["lights", "pluss"]), "four10s", second)
    return np.select([first == "lights", first == "pluss"], ["l12s", "four14s"], default=late)
