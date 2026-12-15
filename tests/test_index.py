import numpy as np
import pandas as pd
import pytest

from ntsg.index import CURRENCIES, DAY_COUNT, GROUPS, INSTRUMENTS, TARGET, Inputs, run_index

NO_REBALANCE = pd.DatetimeIndex([])


def make_inputs(days, equity=None, fut=None, fx=None, rates=None, weights=None):
    days = pd.DatetimeIndex(days)
    n = len(days)
    eq = pd.Series(equity if equity is not None else [100.0] * n, index=days, dtype=float)
    fut_ret = pd.DataFrame(0.0, index=days, columns=INSTRUMENTS)
    for name, values in (fut or {}).items():
        fut_ret[name] = values
    fx_df = pd.DataFrame(1.0, index=days, columns=["EUR", "GBP", "JPY"])
    for name, values in (fx or {}).items():
        fx_df[name] = values
    rates_df = pd.DataFrame(0.0, index=days, columns=CURRENCIES)
    for name, values in (rates or {}).items():
        rates_df[name] = values
    w = pd.Series({"USD": 0.0, "EUR": 0.0, "GBP": 0.0, "JPY": 0.0})
    w.update(pd.Series(weights or {"USD": 1.0}))
    return Inputs(days=days, equity=eq, fut_ret=fut_ret, fx=fx_df, rates=rates_df, weights_at=lambda d: w)


def regulation_formula(inp: Inputs, rebalance: pd.DatetimeIndex) -> np.ndarray:
    """Livello con la formula dei pesi derivati del regolamento (DW, DWB, DWC), senza straordinari."""
    days = inp.days
    eq = inp.equity.to_numpy()
    fut = inp.fut_ret[INSTRUMENTS].to_numpy()
    fx = inp.fx.assign(USD=1.0)[CURRENCIES].to_numpy()
    rates = inp.rates[CURRENCIES].to_numpy() / 100
    ccy = np.array([CURRENCIES.index(c) for g, items in GROUPS.items() for c in [g] * len(items)])
    size = np.array([len(items) for items in GROUPS.values() for _ in items], dtype=float)
    dc = np.array([DAY_COUNT[c] for c in CURRENCIES], dtype=float)

    def reset(d):
        w = inp.weights_at(d).reindex(CURRENCIES).to_numpy()
        return np.array([0.9, 0.6, 0.1]), w[ccy] / size, w.copy()

    level = np.empty(len(days))
    level[0] = 1000.0
    dw, dwb, dwc = reset(days[0])
    for i in range(1, len(days)):
        x = fx[i] / fx[i - 1]
        r_eq = eq[i] / eq[i - 1] - 1
        r_b = dwb @ (fut[i] * x[ccy])
        g = (1 + rates[i - 1] * (days[i] - days[i - 1]).days / dc) * x - 1
        r_c = dwc @ g
        r = np.array([r_eq, r_b, r_c])
        level[i] = level[i - 1] * (1 + dw @ r)
        dw = dw * (1 + r) * level[i - 1] / level[i]
        dwb = dwb * (1 + fut[i]) * x[ccy] / (1 + r_b)
        dwc = dwc * (1 + g) / (1 + r_c)
        if days[i] in set(rebalance):
            dw, dwb, dwc = reset(days[i])
    return level


@pytest.fixture
def random_inputs():
    rng = np.random.default_rng(7)
    days = pd.bdate_range("2010-01-04", periods=300)
    n = len(days)
    inp = make_inputs(
        days,
        equity=100 * np.cumprod(1 + rng.normal(0, 0.003, n)),
        fut={name: rng.normal(0, 0.001, n) for name in INSTRUMENTS},
        fx={c: np.cumprod(1 + rng.normal(0, 0.002, n)) for c in ["EUR", "GBP", "JPY"]},
        rates={c: np.full(n, r) for c, r in zip(CURRENCIES, [2.0, 1.0, 1.5, 0.1])},
        weights={"USD": 0.6, "EUR": 0.2, "GBP": 0.1, "JPY": 0.1})
    return inp, pd.DatetimeIndex([days[100], days[200]])


def test_matches_regulation_formula_without_breaches(random_inputs):
    inp, quarters = random_inputs
    res = run_index(inp, quarters)
    assert "straordinario" not in set(res["rebalance"])
    assert res["level"].to_numpy() == pytest.approx(regulation_formula(inp, quarters), rel=1e-12)


def test_portfolio_is_90_60_10_after_each_rebalance(random_inputs):
    inp, quarters = random_inputs
    res = run_index(inp, quarters)
    for d in [inp.days[0], *quarters]:
        row = res.loc[d]
        assert (row["equity"], row["bonds_notional"], row["cash"]) == pytest.approx((0.9, 0.6, 0.1))
        assert row["variation_margin"] == 0.0
        assert row["notional_BUND"] == pytest.approx(0.6 * 0.2 / 3)
        assert row["cash_EUR"] == pytest.approx(0.1 * 0.2)


def test_capital_adds_up_to_nav(random_inputs):
    inp, quarters = random_inputs
    res = run_index(inp, quarters)
    assert (res["equity"] + res["cash"] + res["variation_margin"]).to_numpy() == pytest.approx(1.0, abs=1e-12)
    parts = res[[f"notional_{i}" for i in INSTRUMENTS]].sum(axis=1)
    assert parts.to_numpy() == pytest.approx(res["bonds_notional"].to_numpy(), abs=1e-12)


def test_equity_move_without_breach():
    res = run_index(make_inputs(["2008-03-03", "2008-03-04"], equity=[100.0, 110.0]), NO_REBALANCE)
    assert res["level"].iloc[0] == 1000.0
    assert res["rebalance"].iloc[0] == "base"
    assert res["level"].iloc[1] == pytest.approx(1090.0)
    assert res["equity"].iloc[1] == pytest.approx(0.9 * 1.1 / 1.09)
    assert res["rebalance"].iloc[1] == ""


def test_equity_move_triggers_extraordinary_rebalance():
    res = run_index(make_inputs(["2008-03-03", "2008-03-04"], equity=[100.0, 120.0]), NO_REBALANCE)
    assert res["level"].iloc[1] == pytest.approx(1180.0)
    assert res["rebalance"].iloc[1] == "straordinario"
    assert res["equity_pre"].iloc[1] == pytest.approx(1080 / 1180)
    assert list(res[["equity", "bonds_notional", "cash"]].iloc[1]) == pytest.approx([0.90, 0.60, 0.10])


def test_quarterly_wins_over_extraordinary_same_day():
    days = pd.DatetimeIndex(["2008-05-29", "2008-05-30"])
    res = run_index(make_inputs(days, equity=[100.0, 120.0]), pd.DatetimeIndex(["2008-05-30"]))
    assert res["rebalance"].iloc[1] == "trimestrale"


def test_bond_band_uses_true_notional():
    # Euro +12%: il nozionale dei futures in EUR vale 0,672 su un NAV di 1,012 (66,4%), fuori fascia,
    # mentre il peso derivato della formula del regolamento (0,6 / 1,012 = 59,3%) non se ne accorge.
    inp = make_inputs(["2008-03-03", "2008-03-04"], fx={"EUR": [1.0, 1.12]}, weights={"EUR": 1.0})
    res = run_index(inp, NO_REBALANCE)
    assert res["level"].iloc[1] == pytest.approx(1012.0)
    assert res["bonds_notional_pre"].iloc[1] == pytest.approx(0.672 / 1.012)
    assert res["rebalance"].iloc[1] == "straordinario"


def test_foreign_future_fx_only_on_daily_pnl_and_cash_fx():
    inp = make_inputs(["2008-03-03", "2008-03-04"], fut={"BUND": [0.0, 0.01]}, fx={"EUR": [1.0, 1.05]},
                      weights={"EUR": 1.0})
    res = run_index(inp, NO_REBALANCE)
    assert res["level"].iloc[1] == pytest.approx(1000 * (1 + 0.6 / 3 * 0.01 * 1.05 + 0.1 * 0.05))
    assert res["notional_BUND"].iloc[1] * res["level"].iloc[1] == pytest.approx(200 * 1.01 * 1.05)


def test_futures_loss_reduces_effective_cash():
    inp = make_inputs(["2008-03-03", "2008-03-04"], fut={"US10": [0.0, -0.05]})
    res = run_index(inp, NO_REBALANCE)
    assert res["level"].iloc[1] == pytest.approx(990.0)
    assert res["variation_margin"].iloc[1] == pytest.approx(-10 / 990)
    assert res["cash"].iloc[1] + res["variation_margin"].iloc[1] == pytest.approx(90 / 990)


def test_cash_accrual_over_weekend():
    inp = make_inputs(["2008-03-07", "2008-03-10"], rates={"USD": [3.6, 3.6]})
    res = run_index(inp, NO_REBALANCE)
    assert res["level"].iloc[1] == pytest.approx(1000 * (1 + 0.1 * 0.036 * 3 / 360))


def test_gbp_cash_uses_365_day_count():
    inp = make_inputs(["2008-03-03", "2008-03-04"], rates={"GBP": [3.65, 3.65]}, weights={"GBP": 1.0})
    res = run_index(inp, NO_REBALANCE)
    assert res["level"].iloc[1] == pytest.approx(1000 * (1 + 0.1 * 0.0365 / 365))


def test_notional_drifts_like_fixed_contracts():
    inp = make_inputs(["2008-03-03", "2008-03-04", "2008-03-05"], fut={"BUND": [0.0, 0.01, 0.01]},
                      weights={"EUR": 1.0})
    res = run_index(inp, NO_REBALANCE)
    assert res["notional_BUND"].iloc[2] == pytest.approx(TARGET["bonds"] / 3 * 1.01 ** 2 * 1000 / res["level"].iloc[2])


def test_nan_in_inputs_raises_with_name_and_date():
    inp = make_inputs(["2008-03-03", "2008-03-04"], rates={"USD": [3.0, np.nan]})
    with pytest.raises(ValueError, match="USD.*2008-03-04"):
        run_index(inp, NO_REBALANCE)


def test_missing_currency_weight_raises_instead_of_zero():
    inp = make_inputs(["2008-03-03", "2008-03-04"])
    inp.weights_at = lambda d: pd.Series({"USD": 0.8, "EUR": 0.1, "GBP": 0.1})
    with pytest.raises(ValueError, match="JPY.*2008-03-03"):
        run_index(inp, NO_REBALANCE)


def test_currency_weights_not_summing_to_one_raise():
    inp = make_inputs(["2008-03-03", "2008-03-04"])
    inp.weights_at = lambda d: pd.Series({"USD": 0.8, "EUR": 0.1, "GBP": 0.0, "JPY": 0.0})
    with pytest.raises(ValueError, match="sommano"):
        run_index(inp, NO_REBALANCE)
