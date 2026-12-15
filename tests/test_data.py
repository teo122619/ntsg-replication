import json

import numpy as np
import pandas as pd
import pytest

from ntsg.data import load_fred_fx, load_msci, load_rates, on_days

BOJ_HEADER = """STATUS,200
MESSAGEID,M181000I
MESSAGE,Successfully completed
DATE,2026-12-14T18:46:00.389+09:00
PARAMETER,FORMAT,CSV
PARAMETER,LANG,EN
PARAMETER,DB,FM01
PARAMETER,STARTDATE,200701
PARAMETER,ENDDATE,202404
PARAMETER,STARTPOSITION,
NEXTPOSITION,
SERIES_CODE,NAME_OF_TIME_SERIES,UNIT,FREQUENCY,CATEGORY,LAST_UPDATE,SURVEY_DATES,VALUES
"""
BOJ_ROW = 'STRDCLUCON,"Call Rate, Uncollateralized Overnight, Average (Daily)",percent per annum,DAILY,Call Rate,20261214,{d},{v}\n'
ECB_HEADER = "KEY,FREQ,BENCHMARK_ITEM,DATA_TYPE_EST,TIME_PERIOD,OBS_VALUE,OBS_STATUS,TITLE\n"


def write_rates(folder):
    (folder / "fred-DFF.csv").write_text("observation_date,DFF\n2018-04-02,1.68\n2018-04-03,1.69\n")
    (folder / "fred-SOFR.csv").write_text("observation_date,SOFR\n2018-04-03,1.83\n")
    (folder / "fred-IUDSOIA.csv").write_text("observation_date,IUDSOIA\n2019-09-30,0.71\n")
    (folder / "ecb-eonia.csv").write_text(ECB_HEADER + 'EON.D,D,X,RATE,2019-09-30,-0.45,A,"titolo, con virgola"\n')
    (folder / "ecb-estr.csv").write_text(ECB_HEADER + 'EST.B,B,X,WT,2019-10-01,-0.549,A,"Euro short-term rate"\n')
    (folder / "boj-call-rate.csv").write_text(
        BOJ_HEADER + BOJ_ROW.format(d="20190929", v="null") + BOJ_ROW.format(d="20190930", v="-0.06"))


def test_load_msci_parses_dates_and_levels(tmp_path):
    p = tmp_path / "w.json"
    p.write_text(json.dumps({"indexes": {"INDEX_LEVELS": [
        {"calc_date": 20080303, "level_eod": 101.5}, {"calc_date": 20080229, "level_eod": 100.0}]}}))
    s = load_msci(p)
    assert list(s.index) == [pd.Timestamp("2008-02-29"), pd.Timestamp("2008-03-03")]
    assert list(s.values) == [100.0, 101.5]


def test_load_rates_applies_proxies(tmp_path):
    write_rates(tmp_path)
    r = load_rates(tmp_path)
    assert list(r.columns) == ["USD", "EUR", "GBP", "JPY"]
    assert r.loc["2018-04-02", "USD"] == 1.68
    assert r.loc["2018-04-03", "USD"] == 1.83
    assert r.loc["2019-09-30", "EUR"] == -0.45  # EONIA così com'è, senza scarto verso l'€STR
    assert r.loc["2019-10-01", "EUR"] == -0.549
    assert r.loc["2019-09-30", "GBP"] == 0.71
    assert r.loc["2019-09-30", "JPY"] == -0.06
    assert np.isnan(r.loc["2019-09-29", "JPY"])


def test_on_days_fills_forward_from_non_calc_dates():
    s = pd.Series([4.0, 5.0], index=pd.to_datetime(["2008-02-28", "2008-03-01"]))
    out = on_days(s, pd.DatetimeIndex(["2008-02-29", "2008-03-03"]))
    assert list(out.values) == [4.0, 5.0]


def test_missing_file_names_the_path(tmp_path):
    with pytest.raises(FileNotFoundError, match="manca.json"):
        load_msci(tmp_path / "manca.json")


def test_on_days_accepts_holiday_gap_within_limit():
    # Golden Week 2019: ultimo tasso il 26 aprile, riapertura il 7 maggio (11 giorni)
    s = pd.Series([-0.06], index=pd.to_datetime(["2019-04-26"]), name="JPY")
    out = on_days(s, pd.DatetimeIndex(["2019-05-07"]))
    assert out.loc["2019-05-07"] == -0.06


def test_on_days_rejects_value_older_than_limit():
    # file troncato: l'ultimo valore non può essere ripetuto per settimane senza avviso
    frame = pd.DataFrame({"USD": [1.0, 1.1], "EUR": [2.0, None]}, index=pd.to_datetime(["2020-01-02", "2020-01-20"]))
    with pytest.raises(ValueError, match="EUR.*2020-01-02.*2020-01-20"):
        on_days(frame, pd.DatetimeIndex(["2020-01-20"]))


def test_on_days_rejects_day_before_first_value():
    s = pd.Series([1.0], index=pd.to_datetime(["2020-01-10"]), name="GBP")
    with pytest.raises(ValueError, match="GBP"):
        on_days(s, pd.DatetimeIndex(["2020-01-09"]))


def test_load_fred_fx_gives_usd_per_unit_and_skips_holidays(tmp_path):
    (tmp_path / "fred-DEXUSEU.csv").write_text("observation_date,DEXUSEU\n2008-02-28,1.5\n2008-02-29,\n")
    (tmp_path / "fred-DEXUSUK.csv").write_text("observation_date,DEXUSUK\n2008-02-28,2.0\n2008-02-29,1.98\n")
    (tmp_path / "fred-DEXJPUS.csv").write_text("observation_date,DEXJPUS\n2008-02-28,105.0\n2008-02-29,104.0\n")
    fx = load_fred_fx(tmp_path)
    assert list(fx.columns) == ["EUR", "GBP", "JPY"]
    assert fx.loc["2008-02-28", "EUR"] == 1.5 and np.isnan(fx.loc["2008-02-29", "EUR"])
    assert fx.loc["2008-02-29", "JPY"] == pytest.approx(1 / 104.0)
