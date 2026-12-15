"""Caricatori dei file grezzi scaricati da `python -m ntsg.scarica`: MSCI, pysystemtrade, cambi FRED, tassi.

Ogni caricatore legge un file così come è stato scaricato (formati diversi per fonte) e restituisce
una serie o una tabella con indice di date, senza riempire i buchi: il riempimento sta in `on_days`,
con un limite di giorni oltre il quale un dato vecchio è un errore e non un festivo.
"""
import csv
import json
from pathlib import Path
from typing import Sequence

import pandas as pd

# I tassi del regolamento (SOFR, €STR) partono dopo il 2008: prima si usano i loro predecessori.
SOFR_START = pd.Timestamp("2018-04-03")   # prima: Fed funds effettivo (differenza di pochi punti base)
ESTR_START = pd.Timestamp("2019-10-01")   # prima: EONIA, senza lo scarto di 8,5 pb (docs/scelte.md)
# Giorni di calendario oltre i quali un valore riempito in avanti è un errore: sopra la chiusura
# legittima più lunga (Golden Week 2019, 11 giorni), sotto un file troncato.
MAX_STALE_DAYS = 15
# Cambi H.10 della Fed (mezzogiorno di New York) via FRED: file, valuta, da invertire (JPY per USD).
FRED_FX = {"EUR": ("fred-DEXUSEU.csv", False), "GBP": ("fred-DEXUSUK.csv", False), "JPY": ("fred-DEXJPUS.csv", True)}


def _require(path: Path) -> Path:
    """Il percorso, oppure un errore che lo nomina se il file non c'è."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"file di dati mancante: {path}")
    return path


def load_msci(path: Path) -> pd.Series:
    """Livelli giornalieri di un indice MSCI dal JSON dell'endpoint `getLevelDataForGraph`."""
    levels = json.loads(_require(path).read_text())["indexes"]["INDEX_LEVELS"]
    s = pd.Series({pd.Timestamp(str(x["calc_date"])): float(x["level_eod"]) for x in levels})
    return s.sort_index()


def load_country_prices(folder: Path, codes: Sequence[str]) -> pd.DataFrame:
    """Indici di prezzo USD dei paesi, una colonna per codice MSCI."""
    return pd.DataFrame({c: load_msci(Path(folder) / f"{c}.json") for c in codes})


def load_multiple_prices(path: Path) -> pd.DataFrame:
    """CSV `multiple_prices` di pysystemtrade, con `DATETIME` convertito."""
    df = pd.read_csv(_require(path))
    df["DATETIME"] = pd.to_datetime(df["DATETIME"])
    return df


def load_fred_fx(folder: Path) -> pd.DataFrame:
    """Cambi FRED in USD per unità di EUR, GBP, JPY; NaN nei festivi USA (riempiti da `on_days`)."""
    out = {}
    for ccy, (name, invert) in FRED_FX.items():
        s = _fred(Path(folder) / name)
        out[ccy] = 1.0 / s if invert else s
    return pd.DataFrame(out).sort_index()


def _fred(path: Path) -> pd.Series:
    """CSV di FRED: colonna `observation_date` e una colonna di valori; i valori vuoti diventano NaN."""
    df = pd.read_csv(_require(path))
    return pd.Series(pd.to_numeric(df.iloc[:, 1], errors="coerce").values,
                     index=pd.to_datetime(df["observation_date"]))


def _ecb(path: Path) -> pd.Series:
    """CSV del Data Portal BCE (`format=csvdata`): colonne `TIME_PERIOD` e `OBS_VALUE`."""
    df = pd.read_csv(_require(path))
    return pd.Series(pd.to_numeric(df["OBS_VALUE"], errors="coerce").values,
                     index=pd.to_datetime(df["TIME_PERIOD"]))


def _boj(path: Path) -> pd.Series:
    """CSV dell'API della Banca del Giappone: intestazione libera fino alla riga `SERIES_CODE`, poi
    data in colonna 7 (AAAAMMGG) e valore in colonna 8 ("null" se manca)."""
    values = {}
    with open(_require(path), newline="") as f:
        rows = csv.reader(f)
        for row in rows:
            if row and row[0] == "SERIES_CODE":
                break
        for row in rows:
            if len(row) >= 8:
                values[pd.Timestamp(row[6])] = pd.to_numeric(row[7], errors="coerce")
    return pd.Series(values, dtype=float)


def load_rates(folder: Path) -> pd.DataFrame:
    """Tassi overnight in % annuo per USD, EUR, GBP, JPY, con le proxy, senza riempimento.

    USD = SOFR dal 2018-04-03, prima Fed funds effettivo; EUR = €STR dal 2019-10-01,
    prima EONIA; GBP = SONIA; JPY = call rate overnight BoJ.
    """
    folder = Path(folder)
    sofr, dff = _fred(folder / "fred-SOFR.csv"), _fred(folder / "fred-DFF.csv")
    estr, eonia = _ecb(folder / "ecb-estr.csv"), _ecb(folder / "ecb-eonia.csv")
    usd = pd.concat([dff[dff.index < SOFR_START], sofr[sofr.index >= SOFR_START]])
    eur = pd.concat([eonia[eonia.index < ESTR_START], estr[estr.index >= ESTR_START]])
    out = pd.DataFrame({"USD": usd, "EUR": eur,
                        "GBP": _fred(folder / "fred-IUDSOIA.csv"), "JPY": _boj(folder / "boj-call-rate.csv")})
    return out.sort_index()


def on_days(frame: pd.Series | pd.DataFrame, days: pd.DatetimeIndex,
            max_stale_days: int = MAX_STALE_DAYS) -> pd.Series | pd.DataFrame:
    """Ultimo valore disponibile per ogni giorno di `days` (riempimento in avanti sull'unione delle date).

    Errore se per un giorno l'ultimo valore manca o ha più di `max_stale_days` giorni di calendario:
    weekend e festività restano sotto il limite, un file interrotto no.
    """
    is_series = isinstance(frame, pd.Series)
    df = frame.to_frame(frame.name if frame.name is not None else "serie") if is_series else frame
    union = df.index.union(days)
    for column in df.columns:
        obs = df[column].dropna()
        last = pd.Series(obs.index, index=obs.index).reindex(union).ffill().reindex(days)
        stale = last.isna() | (pd.Series(days, index=days) - last > pd.Timedelta(days=max_stale_days))
        if stale.any():
            day = stale.index[stale][0]
            what = "nessun valore precedente" if pd.isna(last[day]) else f"ultimo valore del {last[day].date()}"
            raise ValueError(f"{column}: {what} per il {day.date()}, oltre {max_stale_days} giorni")
    filled = df.reindex(union).ffill().reindex(days)
    return filled.iloc[:, 0].rename(frame.name) if is_series else filled
