"""Il future incorpora il costo della leva? Confronto anno per anno sul Treasury 2 anni.

Uso: python verifiche/costo_leva.py [--dati dati]   (serve DGS2: `python -m ntsg.scarica --verifiche`)

Confronta il rendimento del future US2 della ricostruzione con il rendimento totale stimato di un
titolo a 2 anni (FRED DGS2) e con la liquidità in USD. Se il prezzo del future incorpora il
finanziamento, il future rende come titolo − liquidità, non come il titolo; per questo il motore non
sottrae il tasso. Atteso, 2008–2024: future +2,4%, titolo +16,8%, titolo − liquidità −0,7%.

Titolo stimato: cedola maturata y·giorni/365 − duration modificata di un titolo alla pari a 2 anni × Δy,
con tasso a scadenza costante (ignora lo scorrimento lungo la curva del titolo consegnabile).
"""
import pandas as pd

from _comune import dati
from ntsg.__main__ import END, START, build_inputs

raw = dati(__doc__.splitlines()[0])
inp, _, _, _ = build_inputs(raw, START, END)
dgs2 = pd.read_csv(raw / "esterni" / "fred-DGS2.csv", index_col=0, parse_dates=True).iloc[:, 0]
dgs2 = pd.to_numeric(dgs2, errors="coerce").dropna() / 100
days = inp.days
y = dgs2.reindex(days.union(dgs2.index)).ffill().reindex(days)
ncd = days.to_series().diff().dt.days
yp = y.shift(1)
duration = (1 - (1 + yp / 2) ** -4) / yp
df = pd.DataFrame({
    "future": inp.fut_ret["US2"],
    "titolo": yp * ncd / 365 - duration * y.diff(),
    "liquidita": inp.rates["USD"].shift(1) / 100 * ncd / 360,
}).iloc[1:]
year = df.index.year
out = df.groupby(year).apply(lambda d: (1 + d).prod() - 1)
out["titolo_meno_liquidita"] = (1 + df["titolo"] - df["liquidita"]).groupby(year).prod() - 1
out["scarto"] = out["future"] - out["titolo_meno_liquidita"]
print("rendimenti annui in %")
print((out * 100).round(2).to_string())
total = (1 + df).prod() - 1
print(f"intero periodo: future {total['future']:.1%}, titolo {total['titolo']:.1%}, "
      f"titolo − liquidità {(1 + df['titolo'] - df['liquidita']).prod() - 1:.1%}")
