"""Allineamento al giorno dei cambi e dei futures di pysystemtrade, contro serie ufficiali.

Uso: python verifiche/allineamento.py [--dati dati]   (dati di `python -m ntsg.scarica --verifiche`)

Serie di confronto, 2007-01-01 → 2024-04-30: cambi H.10 della Fed (FRED DEXUSEU, DEXUSUK, DEXJPUS, già
fra i dati di base); rendimenti dei Treasury a 2, 10 e 30 anni (FRED DGS2, DGS10, DGS30); curva AAA
dell'area euro a 2, 10 e 30 anni (BCE, YC); par yield del Gilt a 10 anni (Bank of England, IUDMNPY);
JGB a 10 anni (Ministero delle Finanze giapponese).

Stampa:
1. cambi: mese per mese, R se il cambio di pysystemtrade del giorno t segue il FRED del giorno t−1
   (ritardo di un giorno), A se segue quello del giorno t, ? se incerto (correlazioni dei rendimenti
   giornalieri, soglia 0,3). Atteso: R fino a febbraio 2016, da novembre 2016 a marzo 2018 e in gran
   parte del 2023–2024; per questo `ntsg` usa i cambi FRED.
2. futures: anno per anno, correlazione del rendimento locale calcolato da `ntsg` con −Δ rendimento del
   titolo dello stesso giorno e del giorno prima (S allineato, P in ritardo, N in anticipo, ? incerto),
   con la regola del codice (ultima barra oraria per contratto; JGB alla riga delle 23:00) e con la
   riga delle 23:00 per tutti. Atteso: con la riga delle 23:00, P per US10, US20 e Bund nel 2019 e
   correlazioni col giorno prima alte nel 2018 e 2020; con la regola del codice, S ovunque tranne il
   Bund del 2008, incerto con entrambe le regole.
"""
import pandas as pd

from _comune import dati
from ntsg.data import load_msci, load_multiple_prices
from ntsg.futures import CLOSE_AT_23, daily_contract_prices, daily_front, local_returns

RAW = dati(__doc__.splitlines()[0])
PST = RAW / "pysystemtrade-bbf5cf8"
EXT = RAW / "esterni"


def fred(path):
    x = pd.read_csv(path, index_col=0, parse_dates=True).iloc[:, 0]
    return pd.to_numeric(x, errors="coerce").dropna()


def ecb(maturity):
    x = pd.read_csv(EXT / f"ecb-yc-{maturity}.csv")
    return pd.Series(pd.to_numeric(x["OBS_VALUE"], errors="coerce").values,
                     index=pd.to_datetime(x["TIME_PERIOD"])).dropna()


def boe():
    x = pd.read_csv(EXT / "boe-IUDMNPY.csv")
    return pd.Series(pd.to_numeric(x.iloc[:, 1], errors="coerce").values,
                     index=pd.to_datetime(x["DATE"], format="%d %b %Y")).dropna()


def mof():
    x = pd.read_csv(EXT / "mof-jgbcme-all.csv", skiprows=1)
    x = x[x["Date"].str.match(r"^\d{4}/")]
    return pd.Series(pd.to_numeric(x["10Y"], errors="coerce").values,
                     index=pd.to_datetime(x["Date"], format="%Y/%m/%d")).dropna()


def pst_fx(name):
    x = pd.read_csv(PST / "fx_prices_csv" / f"{name}.csv", parse_dates=["DATETIME"])
    return pd.Series(x["PRICE"].values, index=x["DATETIME"].dt.normalize()).groupby(level=0).last()


YIELDS = {"US2": lambda: fred(EXT / "fred-DGS2.csv"), "US10": lambda: fred(EXT / "fred-DGS10.csv"),
          "US20": lambda: fred(EXT / "fred-DGS30.csv"), "SHATZ": lambda: ecb("2Y"), "BUND": lambda: ecb("10Y"),
          "BUXL": lambda: ecb("30Y"), "GILT": boe, "JGB": mof}


def tag(same, prev, nxt):
    if same > max(prev, nxt) + 0.2:
        return "S"
    if prev > max(same, nxt) + 0.2:
        return "P"
    return "N" if nxt > max(same, prev) + 0.2 else "?"


def fx_by_month():
    print("1. Cambi pysystemtrade contro FRED, per mese (R ritardo di un giorno, A allineato, ? incerto)")
    pairs = {"EUR": ("EURUSD", "fred-DEXUSEU.csv", False), "GBP": ("GBPUSD", "fred-DEXUSUK.csv", False),
             "JPY": ("JPYUSD", "fred-DEXJPUS.csv", True)}
    labels = {}
    for ccy, (pst_name, fred_name, invert) in pairs.items():
        f = fred(RAW / "cambi" / fred_name)
        f = 1 / f if invert else f
        p = pst_fx(pst_name)
        idx = p.index.intersection(f.index)
        idx = idx[(idx >= "2008-01-01") & (idx <= "2024-03-31")]
        df = pd.DataFrame({"p": p.reindex(idx).pct_change(), "f": f.reindex(idx).pct_change()})
        df["fl"] = df["f"].shift(1)
        df = df.dropna()
        out = {}
        for m, g in df.groupby(df.index.to_period("M")):
            s, lag = g["p"].corr(g["f"]), g["p"].corr(g["fl"])
            out[m] = "R" if lag > s + 0.3 else ("A" if s > lag + 0.3 else "?")
        labels[ccy] = pd.Series(out)
    lab = pd.DataFrame(labels)
    for y in range(2008, 2025):
        row = lab[lab.index.year == y]
        print(" ", y, "  ".join(f"{c}:{''.join(row[c].tolist())}" for c in lab.columns))


def futures_by_year(all_days):
    print("2. Futures contro −Δ rendimento del titolo, per anno: etichetta, corr stesso giorno / giorno prima")
    for rule in ("regola del codice (ultima barra oraria; JGB alla riga delle 23:00)", "riga delle 23:00 per tutti"):
        print(f"  regola: {rule}")
        for name, get in YIELDS.items():
            raw = load_multiple_prices(PST / "multiple_prices_csv" / f"{name}.csv")
            hourly = rule.startswith("regola del codice") and name not in CLOSE_AT_23
            prices, open_ = daily_contract_prices(raw, all_days, hourly)
            r = local_returns(prices, open_, daily_front(raw, all_days, hourly), all_days)
            r = r[r["flag"].isin(["", "fronte"])]["ret"]
            dy = -get().diff()
            idx = r.index.intersection(dy.index)
            df = pd.DataFrame({"r": r.reindex(idx), "dy": dy.reindex(idx)})
            df["p"], df["n"] = df["dy"].shift(1), df["dy"].shift(-1)
            df = df.dropna()
            df = df[(df.index >= "2008-03-01") & (df.index <= "2024-03-28")]
            cells = []
            for y, g in df.groupby(df.index.year):
                s, p, n = g["r"].corr(g["dy"]), g["r"].corr(g["p"]), g["r"].corr(g["n"])
                cells.append(f"{str(y)[2:]}:{tag(s, p, n)}{s:.1f}/{p:.1f}")
            print(f"    {name:6s}", " ".join(cells))


if __name__ == "__main__":
    fx_by_month()
    futures_by_year(load_msci(RAW / "msci" / "world-990100-netr-usd-daily.json").index)
