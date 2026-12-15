"""Comando unico: `python -m ntsg [--dati <cartella>] [--out <cartella>]` → `<out>/serie.csv`.

I dati si scaricano prima con `python -m ntsg.scarica` (default di entrambi i comandi: `dati/`
nella cartella corrente; l'uscita va in `output/`).

Passi:
1. legge i dati grezzi (MSCI, pysystemtrade, cambi FRED, tassi overnight) e controlla che ci siano tutti;
2. ricava i pesi per valuta dell'MSCI World a ogni ribilanciamento trimestrale (`weights.py`);
3. calcola i rendimenti locali degli otto futures (`futures.py`), col Buxl stimato dal Bund fino al 2015;
4. porta cambi e tassi sui giorni di calcolo, riempiendo i festivi entro 15 giorni (`data.on_days`);
5. ricostruisce il portafoglio giorno per giorno (`index.py`) e scrive la serie (`output.py`).
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

from ntsg.calendar import rebalance_dates
from ntsg.data import FRED_FX, load_country_prices, load_fred_fx, load_msci, load_multiple_prices, load_rates, on_days
from ntsg.futures import instrument_returns, with_buxl_proxy
from ntsg.index import INSTRUMENTS, Inputs, run_index
from ntsg.output import data_notes, write_series
from ntsg.weights import COUNTRIES, FOUR, drifted_currency_weights, quarterly_weights

DEFAULT_DATA = Path("dati")      # come in `python -m ntsg.scarica`
DEFAULT_OUT = Path("output")

# Primo ribilanciamento con tutti gli otto futures (lo Schatz parte il 2007-12-05) e ultimo giorno coi
# prezzi pysystemtrade (commit bbf5cf8).
START, END = pd.Timestamp("2008-02-29"), pd.Timestamp("2024-03-28")
NETR = Path("msci") / "world-990100-netr-usd-daily.json"
PRICES = Path("msci") / "price-usd-daily"
PST = Path("pysystemtrade-bbf5cf8")
FX = Path("cambi")
RATE_FILES = ["fred-SOFR.csv", "fred-DFF.csv", "ecb-estr.csv", "ecb-eonia.csv", "fred-IUDSOIA.csv", "boj-call-rate.csv"]
# Errore massimo accettato dell'identità World = somma dei paesi: sopra, i pesi valutari non sono affidabili
# (una data di revisione MSCI sbagliata o un paese mancante). Sui dati veri il massimo è 6,8e-5.
MAX_IDENTITY_ERROR = 1e-3


def required_files(raw: Path) -> list[Path]:
    files = [raw / NETR, raw / PRICES / "990100.json"]
    files += [raw / PRICES / f"{c}.json" for c in COUNTRIES]
    files += [raw / PST / "multiple_prices_csv" / f"{i}.csv" for i in INSTRUMENTS]
    files += [raw / FX / name for name, _ in FRED_FX.values()]
    files += [raw / "tassi" / f for f in RATE_FILES]
    return files


def build_inputs(raw: Path, start: pd.Timestamp, end: pd.Timestamp
                 ) -> tuple[Inputs, pd.DatetimeIndex, pd.DataFrame, pd.DataFrame]:
    """Input del motore, date dei ribilanciamenti trimestrali, pesi trimestrali e marcatori dei futures."""
    raw = Path(raw)
    for f in required_files(raw):
        if not f.is_file():
            raise FileNotFoundError(f"file di dati mancante: {f}")

    # Giorni di calcolo = giorni in cui MSCI calcola il World (anche festivi di singole borse).
    netr = load_msci(raw / NETR)
    all_days = netr.index
    days = all_days[(all_days >= start) & (all_days <= end)]
    rebalance = rebalance_dates(all_days, start, end)

    world = load_msci(raw / PRICES / "990100.json")
    countries = load_country_prices(raw / PRICES, list(COUNTRIES))
    weights_q = quarterly_weights(world, countries, rebalance, all_days[-1])
    worst = weights_q["err"].idxmax()
    if weights_q.loc[worst, "err"] > MAX_IDENTITY_ERROR:
        raise ValueError(f"pesi valutari non affidabili: errore dell'identità {weights_q.loc[worst, 'err']:.1e} "
                         f"nel trimestre dal {worst.date()}, oltre {MAX_IDENTITY_ERROR:.0e}")

    returns = {name: instrument_returns(load_multiple_prices(raw / PST / "multiple_prices_csv" / f"{name}.csv"),
                                        name, all_days)
               for name in INSTRUMENTS}
    returns["BUXL"] = with_buxl_proxy(returns["BUXL"], returns["BUND"])
    fut_ret = pd.DataFrame({n: r["ret"] for n, r in returns.items()}).reindex(days)
    flags = pd.DataFrame({n: r["flag"] for n, r in returns.items()}).reindex(days)

    fx = on_days(load_fred_fx(raw / FX), days)
    rates = on_days(load_rates(raw / "tassi"), days)
    codes = list(COUNTRIES)

    def weights_at(d: pd.Timestamp) -> pd.Series:
        """Pesi per valuta il giorno `d`: quelli stimati se `d` è un trimestre, altrimenti quelli del
        trimestre fatti derivare coi prezzi dei paesi (ribilanciamento straordinario)."""
        if d in weights_q.index:
            return weights_q.loc[d, FOUR].astype(float)
        t_k = weights_q.index[weights_q.index <= d][-1]
        return drifted_currency_weights(weights_q.loc[t_k, codes].astype(float), countries, t_k, d)

    inputs = Inputs(days=days, equity=netr.reindex(days), fut_ret=fut_ret, fx=fx, rates=rates, weights_at=weights_at)
    return inputs, rebalance, weights_q, flags


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ntsg", description="Ricostruzione storica dell'indice di NTSG")
    parser.add_argument("--dati", type=Path, default=DEFAULT_DATA, help="cartella dei dati grezzi (default: dati)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="cartella di uscita (default: output)")
    args = parser.parse_args(argv)
    try:
        inputs, rebalance, weights_q, flags = build_inputs(args.dati, START, END)
        result = run_index(inputs, rebalance)
    except FileNotFoundError as exc:
        print(f"errore: {exc}\nper scaricare i dati: python -m ntsg.scarica --dati {args.dati}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"errore: {exc}", file=sys.stderr)
        return 2
    path = write_series(result, inputs.equity, data_notes(flags), args.out / "serie.csv")

    level = result["level"]
    years = (level.index[-1] - level.index[0]).days / 365.25
    counts = result["rebalance"].value_counts()
    print(f"periodo {level.index[0].date()} → {level.index[-1].date()}, livello finale {level.iloc[-1]:.2f}, "
          f"rendimento annuo composto {(level.iloc[-1] / level.iloc[0]) ** (1 / years) - 1:.2%}")
    print(f"ribilanciamenti: {counts.get('trimestrale', 0)} trimestrali, {counts.get('straordinario', 0)} straordinari")
    print(f"scritto {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
