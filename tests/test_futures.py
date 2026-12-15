import pandas as pd
import pytest

from ntsg.futures import daily_contract_prices, daily_front, local_returns, with_buxl_proxy

COLUMNS = ["DATETIME", "CARRY", "CARRY_CONTRACT", "PRICE", "PRICE_CONTRACT", "FORWARD", "FORWARD_CONTRACT"]
NAN = float("nan")


def raw(rows):
    """rows: (datetime, carry, carry_c, price, price_c, fwd, fwd_c)."""
    df = pd.DataFrame(rows, columns=COLUMNS)
    df["DATETIME"] = pd.to_datetime(df["DATETIME"])
    return df


def price_row(when, price, contract):
    return (when, NAN, contract, price, contract, NAN, contract)


def returns(rows, days):
    df = raw(rows)
    prices, open_ = daily_contract_prices(df, days)
    return local_returns(prices, open_, daily_front(df, days), days)


def test_last_price_of_day_by_time_even_if_rows_unsorted():
    days = pd.DatetimeIndex(["2008-03-03"])
    rows = [price_row("2008-03-03 21:00", 101.0, 20080600), price_row("2008-03-03 16:00", 100.0, 20080600)]
    prices, open_ = daily_contract_prices(raw(rows), days)
    assert prices.loc["2008-03-03", 20080600] == 101.0
    assert bool(open_.loc["2008-03-03"])


def test_hourly_bar_wins_over_lagged_23_row():
    # US10 2019: la riga delle 23:00 riporta la chiusura del giorno prima, le barre orarie sono del giorno
    days = pd.bdate_range("2019-08-22", "2019-08-23")
    rows = [price_row("2019-08-22 21:45", 164.0, 20190900), price_row("2019-08-22 23:00", 164.8, 20190900),
            price_row("2019-08-23 21:45", 165.5, 20190900), price_row("2019-08-23 23:00", 164.0, 20190900)]
    df = raw(rows)
    prices, _ = daily_contract_prices(df, days)
    assert list(prices[20190900]) == [164.0, 165.5]
    assert list(daily_front(df, days)["price"]) == [164.0, 165.5]


def test_23_row_kept_for_contract_without_hourly_bars():
    # barre orarie solo per il principale: il differito si prende dalla riga delle 23:00
    days = pd.DatetimeIndex(["2019-08-22"])
    rows = [price_row("2019-08-22 21:45", 164.0, 20190900),
            (pd.Timestamp("2019-08-22 23:00"), 163.2, 20191200, 164.8, 20190900, 163.2, 20191200)]
    prices, _ = daily_contract_prices(raw(rows), days)
    assert prices.loc["2019-08-22", 20190900] == 164.0
    assert prices.loc["2019-08-22", 20191200] == 163.2


def test_23_row_is_the_close_when_hourly_first_is_off():
    # JGB: le barre orarie dopo la seduta diurna di Osaka sono la seduta notturna del giorno dopo
    days = pd.DatetimeIndex(["2022-03-01"])
    rows = [price_row("2022-03-01 20:00", 151.2, 20220300), price_row("2022-03-01 23:00", 151.0, 20220300)]
    df = raw(rows)
    prices, _ = daily_contract_prices(df, days, hourly_first=False)
    assert prices.loc["2022-03-01", 20220300] == 151.0
    assert daily_front(df, days, hourly_first=False).loc["2022-03-01", "price"] == 151.0


def test_weekend_rows_are_dropped_and_move_lands_on_monday():
    days = pd.bdate_range("2008-03-03", "2008-03-10")
    rows = [price_row("2008-03-07 23:00", 100.0, 20080600), price_row("2008-03-08 12:00", 105.0, 20080600),
            price_row("2008-03-10 23:00", 102.0, 20080600)]
    prices, _ = daily_contract_prices(raw(rows), days)
    assert pd.Timestamp("2008-03-08") not in prices.index
    r = returns(rows, days)
    assert r.loc["2008-03-10", "ret"] == pytest.approx(0.02)
    assert r.loc["2008-03-10", "flag"] == ""


def test_closed_market_gives_zero_and_next_day_full_move():
    days = pd.bdate_range("2008-03-03", "2008-03-05")
    rows = [price_row("2008-03-03 23:00", 100.0, 20080600), price_row("2008-03-05 23:00", 103.0, 20080600)]
    r = returns(rows, days)
    assert r.loc["2008-03-04", "ret"] == 0.0
    assert r.loc["2008-03-04", "flag"] == "chiuso"
    assert r.loc["2008-03-05", "ret"] == pytest.approx(0.03)


def test_front_contract_used_when_index_contract_missing():
    days = pd.bdate_range("2008-02-25", "2008-03-05")
    # il 2008-02-28 l'indice detiene ancora 20080300, ma pysystemtrade ha già rollato su 20080600
    rows = [price_row("2008-02-27 23:00", 100.0, 20080600), price_row("2008-02-28 23:00", 101.0, 20080600)]
    r = returns(rows, days)
    assert r.loc["2008-02-28", "ret"] == pytest.approx(0.01)
    assert r.loc["2008-02-28", "contract"] == 20080600
    assert r.loc["2008-02-28", "flag"] == "fronte"


def test_front_preferred_over_stale_deferred_price():
    # JGB 2008: dopo il roll dell'indice (30-05) il contratto di settembre ha un prezzo fermo a 138,6
    days = pd.bdate_range("2008-05-26", "2008-06-04")
    rows = [(pd.Timestamp("2008-05-29 23:00"), 138.6, 20080900, 134.10, 20080600, 138.6, 20080900),
            (pd.Timestamp("2008-05-30 23:00"), 138.6, 20080900, 134.45, 20080600, 138.6, 20080900),
            (pd.Timestamp("2008-06-02 23:00"), 133.08, 20080900, 133.92, 20080600, 133.08, 20080900)]
    r = returns(rows, days)
    assert r.loc["2008-06-02", "ret"] == pytest.approx(133.92 / 134.45 - 1)
    assert r.loc["2008-06-02", "contract"] == 20080600
    assert r.loc["2008-06-02", "flag"] == "fronte"


def test_pysystemtrade_roll_day_uses_new_front_priced_from_forward():
    days = pd.bdate_range("2008-05-26", "2008-06-04")
    rows = [(pd.Timestamp("2008-06-02 23:00"), 133.08, 20080900, 133.92, 20080600, 133.08, 20080900),
            (pd.Timestamp("2008-06-03 23:00"), 133.08, 20081200, 134.51, 20080900, 133.08, 20081200)]
    r = returns(rows, days)
    assert r.loc["2008-06-03", "ret"] == pytest.approx(134.51 / 133.08 - 1)
    assert r.loc["2008-06-03", "contract"] == 20080900
    assert r.loc["2008-06-03", "flag"] == ""


def test_missing_new_front_price_gives_zero_and_flag():
    days = pd.bdate_range("2008-02-25", "2008-03-05")
    # pysystemtrade passa da marzo a giugno senza prezzo di giugno il giorno prima; il marzo sparisce
    rows = [price_row("2008-02-27 23:00", 100.0, 20080300), price_row("2008-02-28 23:00", 101.0, 20080600)]
    r = returns(rows, days)
    assert r.loc["2008-02-28", "ret"] == 0.0
    assert r.loc["2008-02-28", "flag"] == "mancante"


def test_roll_day_closed_new_contract_priced_from_last_open_day():
    days = pd.bdate_range("2008-02-25", "2008-03-05")
    rows = [(pd.Timestamp("2008-02-28 23:00"), NAN, 20080600, 50.0, 20080300, 100.0, 20080600),
            price_row("2008-03-03 23:00", 101.0, 20080600)]
    r = returns(rows, days)
    assert r.loc["2008-02-29", "flag"] == "chiuso"
    assert r.loc["2008-03-03", "ret"] == pytest.approx(0.01)
    assert r.loc["2008-03-03", "contract"] == 20080600
    assert r.loc["2008-03-03", "flag"] == ""


def test_first_day_has_zero_return():
    days = pd.bdate_range("2008-03-03", "2008-03-04")
    rows = [price_row("2008-03-03 23:00", 100.0, 20080600), price_row("2008-03-04 23:00", 101.0, 20080600)]
    r = returns(rows, days)
    assert r.loc["2008-03-03", "ret"] == 0.0
    assert r.loc["2008-03-03", "flag"] == ""


def test_buxl_proxy_doubles_bund_before_switch():
    idx = pd.DatetimeIndex(["2015-12-02", "2015-12-03", "2015-12-04"])
    bund = pd.DataFrame({"ret": [0.004, 0.01, 0.005], "contract": [20160300] * 3, "flag": ["successivo", "", ""]}, index=idx)
    buxl = pd.DataFrame({"ret": [0.0, 0.0, 0.003], "contract": [20160300] * 3, "flag": ["mancante", "mancante", ""]}, index=idx)
    out = with_buxl_proxy(buxl, bund)
    assert out.loc["2015-12-03", "ret"] == pytest.approx(0.02)
    assert out.loc["2015-12-03", "flag"] == "proxy"
    assert out.loc["2015-12-02", "flag"] == "proxy;successivo"
    assert out.loc["2015-12-04", "ret"] == 0.003
    assert out.loc["2015-12-04", "flag"] == ""


def test_price_column_wins_over_carry_at_same_time():
    days = pd.DatetimeIndex(["2008-03-03"])
    rows = [(pd.Timestamp("2008-03-03 23:00"), 90.0, 20080600, 100.0, 20080600, 95.0, 20080900)]
    prices, _ = daily_contract_prices(raw(rows), days)
    assert prices.loc["2008-03-03", 20080600] == 100.0


def test_day_without_front_price_is_zero_and_move_lands_next_day():
    # US10 2014-04-04: riga con il solo FORWARD; il giorno dopo il movimento si misura dall'ultimo PRICE
    days = pd.bdate_range("2014-04-01", "2014-04-08")
    rows = [(pd.Timestamp("2014-04-03 23:00"), 122.0, 20140900, 123.0, 20140600, 122.0, 20140900),
            (pd.Timestamp("2014-04-04 23:00"), 122.7, 20140900, NAN, 20140600, 122.7, 20140900),
            (pd.Timestamp("2014-04-07 23:00"), 122.9, 20140900, 123.90625, 20140600, 122.9, 20140900)]
    r = returns(rows, days)
    assert r.loc["2014-04-04", "ret"] == 0.0
    assert r.loc["2014-04-04", "flag"] == "mancante"
    assert r.loc["2014-04-07", "ret"] == pytest.approx(123.90625 / 123.0 - 1)
    assert r.loc["2014-04-07", "flag"] == ""


def test_bars_after_23_belong_to_next_session_and_are_dropped():
    # US10 dal 2018: barre da 15 minuti dopo le 23:00 (riapertura CME della seduta dopo)
    days = pd.bdate_range("2018-03-05", "2018-03-06")
    rows = [price_row("2018-03-05 23:00", 100.0, 20180600), price_row("2018-03-05 23:45", 101.0, 20180600),
            price_row("2018-03-06 23:00", 102.0, 20180600)]
    df = raw(rows)
    prices, _ = daily_contract_prices(df, days)
    assert prices.loc["2018-03-05", 20180600] == 100.0
    assert daily_front(df, days).loc["2018-03-05", "price"] == 100.0
    assert returns(rows, days).loc["2018-03-06", "ret"] == pytest.approx(0.02)


def test_roll_after_day_without_front_price_keeps_the_whole_move():
    # giorno senza PRICE seguito dal cambio di principale: il nuovo contratto si misura dall'ultimo giorno
    # con un prezzo principale, così il movimento del giorno senza prezzo non va perso
    days = pd.bdate_range("2014-04-02", "2014-04-07")
    rows = [(pd.Timestamp("2014-04-03 23:00"), 198.0, 20140900, 100.0, 20140600, 198.0, 20140900),
            (pd.Timestamp("2014-04-04 23:00"), 200.0, 20140900, NAN, 20140600, 200.0, 20140900),
            (pd.Timestamp("2014-04-07 23:00"), 205.0, 20141200, 210.0, 20140900, 205.0, 20141200)]
    r = returns(rows, days)
    assert r.loc["2014-04-04", "ret"] == 0.0
    assert r.loc["2014-04-04", "flag"] == "mancante"
    assert r.loc["2014-04-07", "ret"] == pytest.approx(210.0 / 198.0 - 1)
