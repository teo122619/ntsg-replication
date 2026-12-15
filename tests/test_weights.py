import numpy as np
import pandas as pd
import pytest

from ntsg.weights import (COUNTRIES, currency_weights, drifted_currency_weights, estimate_country_weights,
                          quarterly_weights)


def synthetic(codes, weights, days, seed=0):
    """Prezzi casuali dei paesi e World comprato e tenuto coi pesi dati al primo giorno."""
    rng = np.random.default_rng(seed)
    steps = rng.normal(0, 0.01, size=(len(days), len(codes)))
    steps[0] = 0
    prices = pd.DataFrame(100 * np.exp(np.cumsum(steps, axis=0)), index=days, columns=codes)
    world = (prices / prices.iloc[0]) @ pd.Series(weights, index=codes)
    return world, prices


def test_country_list_has_24_codes_and_four_currencies():
    assert len(COUNTRIES) == 24
    assert "870200" not in COUNTRIES and "990100" not in COUNTRIES
    assert sum(1 for v in COUNTRIES.values() if v == "EUR") == 11


def test_recovers_known_weights_on_synthetic_data():
    days = pd.bdate_range("2008-02-29", periods=60)
    world, prices = synthetic(["984000", "939200", "925000"], [0.5, 0.3, 0.2], days)
    w, err = estimate_country_weights(world, prices, days[0], days[-1])
    assert list(w.values) == pytest.approx([0.5, 0.3, 0.2], abs=1e-6)
    assert err < 1e-10


def test_currency_weights_rescale_four_currencies():
    w = pd.Series({"984000": 0.6, "925000": 0.1, "928000": 0.1, "982600": 0.05, "939200": 0.05, "912400": 0.1})
    cw = currency_weights(w)
    assert list(cw.index) == ["USD", "EUR", "GBP", "JPY"]
    assert list(cw.values) == pytest.approx([0.6 / 0.9, 0.2 / 0.9, 0.05 / 0.9, 0.05 / 0.9])


def test_drift_follows_relative_prices():
    t_k, s = pd.Timestamp("2008-02-29"), pd.Timestamp("2008-03-31")
    prices = pd.DataFrame({"984000": [100.0, 120.0], "939200": [100.0, 100.0]}, index=[t_k, s])
    cw = drifted_currency_weights(pd.Series({"984000": 0.5, "939200": 0.5}), prices, t_k, s)
    assert cw["USD"] == pytest.approx(0.6 / 1.1)
    assert cw["JPY"] == pytest.approx(0.5 / 1.1)


def test_membership_excludes_country_outside_period():
    days = pd.bdate_range("2009-11-30", "2010-02-26")
    codes = ["984000", "939200", "925000", "300400"]
    world, prices = synthetic(codes, [0.5, 0.3, 0.2, 0.0], days, seed=1)
    q = quarterly_weights(world, prices, pd.DatetimeIndex(["2009-11-30"]), days[-1])
    assert q.loc["2009-11-30", "300400"] == 0.0
    assert q.loc["2009-11-30", ["USD", "EUR", "GBP", "JPY"]].sum() == pytest.approx(1.0)
    assert q.loc["2009-11-30", "err"] < 1e-10
