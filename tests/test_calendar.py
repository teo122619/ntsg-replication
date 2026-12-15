import pandas as pd

from ntsg.calendar import held_contract, next_quarterly, rebalance_dates

DAYS = pd.bdate_range("2007-12-03", "2009-06-30")


def test_rebalance_dates_last_day_of_quarter_months():
    r = rebalance_dates(DAYS, pd.Timestamp("2008-02-29"), pd.Timestamp("2009-03-31"))
    assert list(r.strftime("%Y-%m-%d")) == ["2008-02-29", "2008-05-30", "2008-08-29", "2008-11-28", "2009-02-27"]


def test_held_contract_rolls_after_close_of_rebalance_day():
    assert held_contract(pd.Timestamp("2008-02-28"), DAYS) == 20080300
    assert held_contract(pd.Timestamp("2008-02-29"), DAYS) == 20080600
    assert held_contract(pd.Timestamp("2008-03-03"), DAYS) == 20080600
    assert held_contract(pd.Timestamp("2008-11-27"), DAYS) == 20081200
    assert held_contract(pd.Timestamp("2008-11-28"), DAYS) == 20090300
    assert held_contract(pd.Timestamp("2008-12-15"), DAYS) == 20090300


def test_next_quarterly():
    assert next_quarterly(20081200) == 20090300
    assert next_quarterly(20080600) == 20080900
