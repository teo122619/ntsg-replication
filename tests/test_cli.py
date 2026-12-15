import numpy as np
import pandas as pd
import pytest

import ntsg.__main__ as cli
from ntsg.__main__ import main
from ntsg.index import INSTRUMENTS, Inputs
from ntsg.output import TER, data_notes, net_of_ter, write_series


def test_main_reports_missing_data_folder(tmp_path, capsys):
    code = main(["--dati", str(tmp_path / "manca"), "--out", str(tmp_path / "o")])
    assert code == 2
    assert "world-990100-netr-usd-daily.json" in capsys.readouterr().err


def test_main_reports_inconsistent_inputs_without_traceback(tmp_path, capsys, monkeypatch):
    days = pd.bdate_range("2008-03-03", periods=2)
    rates = pd.DataFrame(0.0, index=days, columns=["USD", "EUR", "GBP", "JPY"])
    rates.iloc[1, 0] = np.nan
    inp = Inputs(days=days, equity=pd.Series(100.0, index=days),
                 fut_ret=pd.DataFrame(0.0, index=days, columns=INSTRUMENTS),
                 fx=pd.DataFrame(1.0, index=days, columns=["EUR", "GBP", "JPY"]), rates=rates,
                 weights_at=lambda d: pd.Series({"USD": 1.0, "EUR": 0.0, "GBP": 0.0, "JPY": 0.0}))
    monkeypatch.setattr(cli, "build_inputs", lambda raw, start, end: (inp, pd.DatetimeIndex([]), None, None))
    assert main(["--out", str(tmp_path / "o")]) == 2
    assert "errore: valore mancante in tassi, colonna USD, il 2008-03-04" in capsys.readouterr().err
    assert not (tmp_path / "o" / "serie.csv").exists()


def test_main_reports_stale_data_without_traceback(tmp_path, capsys, monkeypatch):
    def stale(raw, start, end):
        raise ValueError("JPY: ultimo valore del 2020-01-02 per il 2020-01-20, oltre 15 giorni")
    monkeypatch.setattr(cli, "build_inputs", stale)
    assert main(["--out", str(tmp_path / "o")]) == 2
    assert "errore: JPY: ultimo valore" in capsys.readouterr().err


def test_main_stops_on_unreliable_currency_weights(tmp_path, capsys, monkeypatch):
    days = pd.bdate_range("2008-02-29", periods=3)
    weights_q = pd.DataFrame({"USD": [1.0], "EUR": [0.0], "GBP": [0.0], "JPY": [0.0], "err": [5e-3]}, index=days[:1])
    monkeypatch.setattr(cli, "quarterly_weights", lambda *args: weights_q)
    monkeypatch.setattr(cli, "load_msci", lambda path: pd.Series(100.0, index=days))
    monkeypatch.setattr(cli, "load_country_prices", lambda folder, codes: pd.DataFrame(index=days))
    monkeypatch.setattr(cli, "required_files", lambda raw: [])
    assert main(["--out", str(tmp_path / "o")]) == 2
    assert "pesi valutari non affidabili: errore dell'identità 5.0e-03 nel trimestre dal 2008-02-29" in capsys.readouterr().err


def test_data_notes_lists_only_marked_futures():
    days = pd.bdate_range("2008-02-29", periods=2)
    flags = pd.DataFrame({"US2": ["", "fronte"], "BUXL": ["proxy", "proxy;chiuso"]}, index=days)
    assert list(data_notes(flags)) == ["BUXL:proxy", "US2:fronte BUXL:proxy;chiuso"]


def test_series_has_msci_rebased_to_1000_and_notes(tmp_path):
    days = pd.bdate_range("2008-02-29", periods=2)
    result = pd.DataFrame({"level": [1000.0, 1010.0], "rebalance": ["base", ""]}, index=days)
    path = write_series(result, pd.Series([3000.0, 3030.0], index=days), pd.Series(["", "US2:fronte"], index=days),
                        tmp_path / "serie.csv")
    table = pd.read_csv(path, index_col=0, parse_dates=True, keep_default_na=False)
    assert list(table.columns) == ["level", "level_net", "msci_world_netr", "rebalance", "data_notes"]
    assert list(table["msci_world_netr"]) == [1000.0, 1010.0]
    assert table["level_net"].iloc[1] == pytest.approx(1010.0 * (1 - TER / 365) ** 3, rel=1e-9)
    assert list(table["data_notes"]) == ["", "US2:fronte"]


def test_ter_is_the_etf_expense_ratio():
    assert TER == 0.0025


def test_net_of_ter_accrues_the_fee_on_calendar_days():
    # Venerdì → lunedì: tre giorni di commissione anche se l'indice calcola solo nei giorni feriali.
    days = pd.DatetimeIndex(["2008-02-29", "2008-03-03", "2008-03-04"])
    net = net_of_ter(pd.Series([1000.0, 1010.0, 1010.0], index=days), 0.0025)
    daily = 1 - 0.0025 / 365
    assert net.iloc[0] == 1000.0
    assert net.iloc[1] == pytest.approx(1010.0 * daily ** 3, rel=1e-12)
    assert net.iloc[2] == pytest.approx(1010.0 * daily ** 4, rel=1e-12)


def test_net_of_ter_costs_about_the_ter_over_a_flat_year():
    days = pd.DatetimeIndex(["2009-01-01", "2010-01-01"])
    net = net_of_ter(pd.Series([1000.0, 1000.0], index=days), 0.0025)
    assert 1 - net.iloc[1] / 1000.0 == pytest.approx(0.0025, abs=5e-6)
