"""Boundary and causality checks independent of saved trials."""

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis/B_budget"))
from control import deadline, route
from packets import decode, reply


def observations(*changes):
    default = dict(Ax=52.0, Ay=2.0, Au=0.4, Aq=3.0, sx=0.30, sy=0.10, Ores=7.0, Oq=15.0)
    return pd.DataFrame([{**default, **change} for change in changes])


class ControlTest(unittest.TestCase):
    def test_local_priority_and_thresholds(self):
        obs = observations(
            dict(Ores=6),
            dict(Ores=6, Oq=14.99),
            dict(Aq=15, Au=-0.30),
            dict(Aq=15, Au=0.6, sy=0.11),
            dict(Aq=1.5),
            dict(Aq=1.5, Au=0.401),
            dict(sx=0.301),
            dict(Ax=61),
        )
        np.testing.assert_array_equal(
            route(obs), ["O", "-", "A", "L", "lights", "-", "pluss", "pluss"]
        )

    def test_early_requests_cannot_change(self):
        first = observations({}, dict(sx=0.31), dict(Aq=0), dict(Aq=0))
        later = observations(dict(Aq=0), dict(Aq=0), {}, dict(Aq=0))
        np.testing.assert_array_equal(deadline(first, later), ["l12s", "four14s", "four10s", "-"])

    def test_no_ground_truth_or_future_scores(self):
        f = observations({}, dict(sx=0.31))
        np.testing.assert_array_equal(route(f), route(f.assign(X=-20, U=5, plussq=50, lightsq=0)))

    def test_feedback(self):
        y = np.linspace(-1, 1, 256) * (1 + 0.37j)
        payload = reply(y, 12)
        self.assertEqual(len(payload), 772)
        np.testing.assert_allclose(decode(payload, 12), y, atol=0.00036)
