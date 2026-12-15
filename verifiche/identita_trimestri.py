"""Identità MSCI World = somma dei paesi su tutti i trimestri, con tutti i 24 paesi ammessi.

Uso: python verifiche/identita_trimestri.py [--dati dati]

Per ogni trimestre stima i pesi per paese coi minimi quadrati non negativi, senza le date di ingresso
e uscita di `ntsg.weights.MEMBERSHIP`, e stampa l'errore massimo dell'identità e i pesi stimati di
Israele (300400) e Grecia (930000). Atteso: errore massimo 6,6e-5; Israele quasi nullo fino a
febbraio 2010 e intorno a 0,37% da fine maggio 2010; la Grecia scende da 0,2–0,4% a circa 0,02% prima
della revisione di novembre 2013 e dopo resta nel rumore della stima. Da qui le date di `MEMBERSHIP`.
"""
import numpy as np
import pandas as pd
from scipy.optimize import nnls

from _comune import dati
from ntsg.data import load_country_prices, load_msci
from ntsg.weights import COUNTRIES, SUM_PENALTY

raw = dati(__doc__.splitlines()[0])
prices = load_country_prices(raw / "msci" / "price-usd-daily", list(COUNTRIES))
world = load_msci(raw / "msci" / "price-usd-daily" / "990100.json")
netr = load_msci(raw / "msci" / "world-990100-netr-usd-daily.json")
print("date del World di prezzo = date del Net TR:", world.index.equals(netr.index),
      "| valori mancanti dei paesi:", int(prices.reindex(netr.index).isna().sum().sum()), "| giorni:", len(netr))

days = netr.index
last = pd.Series(days, index=days).groupby([days.year, days.month]).max()
rebalance = [d for d in last if d.month in (2, 5, 8, 11) and d >= pd.Timestamp("2008-02-29")]
rows = []
for i, t_k in enumerate(rebalance):
    end = rebalance[i + 1] if i + 1 < len(rebalance) else days[-1]
    p, w = prices.loc[t_k:end], world.loc[t_k:end]
    G = (p / p.iloc[0]).iloc[1:].to_numpy()
    g = (w / w.iloc[0]).iloc[1:].to_numpy()
    x, _ = nnls(np.vstack([G, SUM_PENALTY * np.ones(G.shape[1])]), np.concatenate([g, [SUM_PENALTY]]))
    s = pd.Series(x, index=p.columns)
    rows.append((t_k.date(), len(g), np.abs(g - G @ x).max(), s["300400"], s["930000"], x.sum()))
df = pd.DataFrame(rows, columns=["t_k", "giorni", "errore", "Israele", "Grecia", "somma"])
pd.set_option("display.width", 200)
print(df.to_string(float_format=lambda v: f"{v:.2e}"))
print(f"errore massimo su {len(df)} trimestri: {df['errore'].max():.1e}")
