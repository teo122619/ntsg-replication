"""Corsa completa sui dati veri, scaricati con `python -m ntsg.scarica`.

Cerca i dati in `$NTSG_DATI` oppure in `dati/` nella radice del repository; senza dati il modulo si salta.
"""
import os
from pathlib import Path

import pandas as pd
import pytest

from ntsg.__main__ import main
from ntsg.data import load_msci

DATI = Path(os.environ.get("NTSG_DATI", Path(__file__).resolve().parents[1] / "dati"))

pytestmark = pytest.mark.skipif(not (DATI / "msci").is_dir(),
                                reason="dati non scaricati: python -m ntsg.scarica")


@pytest.fixture(scope="module")
def series(tmp_path_factory):
    out = tmp_path_factory.mktemp("output")
    assert main(["--dati", str(DATI), "--out", str(out)]) == 0
    return pd.read_csv(out / "serie.csv", index_col=0, parse_dates=True, keep_default_na=False)


def test_series_spans_period_from_base_1000(series):
    assert series.index[0] == pd.Timestamp("2008-02-29") and series.index[-1] == pd.Timestamp("2024-03-28")
    assert series["level"].iloc[0] == 1000.0
    numeric = series.drop(columns=["rebalance", "data_notes"]).apply(pd.to_numeric)
    assert numeric.notna().all().all()


def test_level_net_is_level_less_the_ter_on_calendar_days(series):
    days = (series.index[-1] - series.index[0]).days
    assert series["level_net"].iloc[0] == 1000.0
    assert series["level_net"].iloc[-1] / series["level"].iloc[-1] == pytest.approx((1 - 0.0025 / 365) ** days, rel=1e-9)


def test_msci_column_is_msci_world_net_rebased(series):
    netr = load_msci(DATI / "msci" / "world-990100-netr-usd-daily.json").reindex(series.index)
    assert series["msci_world_netr"].to_numpy() == pytest.approx((netr / netr.iloc[0] * 1000).to_numpy(), rel=1e-9)


def test_every_rebalance_restores_90_60_10_and_currency_mix(series):
    reb = series[series["rebalance"] != ""]
    assert len(reb[reb["rebalance"] == "trimestrale"]) == 64
    assert reb["equity"].to_numpy() == pytest.approx(0.9)
    assert reb["bonds_notional"].to_numpy() == pytest.approx(0.6)
    assert reb["cash"].to_numpy() == pytest.approx(0.1)
    usd_share = reb[["notional_US2", "notional_US10", "notional_US20"]].sum(axis=1) / 0.6
    assert 0.54 < usd_share.loc["2008-02-29"] < 0.56
    assert 0.78 < usd_share.loc["2024-02-29"] < 0.80


def test_weights_stay_within_bands_between_rebalances(series):
    assert series["equity_pre"].between(0.85 - 0.01, 0.95 + 0.01).all()
    held = series[series["rebalance"] == ""]
    assert held["equity"].between(0.85, 0.95).all()
    assert held["bonds_notional"].between(0.55, 0.65).all()


def test_proxy_marks_buxl_until_switch(series):
    has_proxy = series["data_notes"].str.contains("BUXL:proxy")
    assert has_proxy.loc[:"2015-12-03"].all() and not has_proxy.loc["2015-12-04":].any()
