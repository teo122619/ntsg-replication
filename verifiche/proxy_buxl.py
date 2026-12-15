"""Quale future approssima il Buxl prima del 2015-12-04, quando pysystemtrade non ha prezzi?

Uso: python verifiche/proxy_buxl.py [--dati dati]   (serve US30: `python -m ntsg.scarica --verifiche`)

Sui giorni in comune 2015-12-04 → 2024-03-28 regredisce il rendimento del Buxl su Bund, Treasury 30
anni (US20, il bond classico) e Ultra Bond (US30), da soli e in coppia, su rendimenti giornalieri e
settimanali (questi ultimi riducono lo sfasamento degli orari di chiusura). Chiusura grezza: ultima riga
di ogni giorno, rendimento solo fra due giorni con lo stesso contratto. Atteso: Bund con beta 2,12 e R²
0,80 sui settimanali (1,89 e 0,64 sui giornalieri); da qui il moltiplicatore 2 di `ntsg.futures`.
"""
import numpy as np
import pandas as pd

from _comune import dati

raw = dati(__doc__.splitlines()[0])
folder = raw / "pysystemtrade-bbf5cf8" / "multiple_prices_csv"


def daily(name: str) -> tuple[pd.Series, pd.Series]:
    df = pd.read_csv(folder / f"{name}.csv", parse_dates=["DATETIME"]).dropna(subset=["PRICE"])
    g = df.groupby(df["DATETIME"].dt.normalize()).last()[["PRICE", "PRICE_CONTRACT"]]
    same = g["PRICE_CONTRACT"].eq(g["PRICE_CONTRACT"].shift())
    return (g["PRICE"] / g["PRICE"].shift() - 1).where(same), g["PRICE"]


def fit(y: pd.Series, X: pd.DataFrame) -> tuple[np.ndarray, float, float]:
    X1 = np.column_stack([np.ones(len(X))] + [X[c] for c in X.columns])
    b, *_ = np.linalg.lstsq(X1, y, rcond=None)
    res = y - X1 @ b
    return b[1:], 1 - res.var() / y.var(), res.std() * np.sqrt(252)


names = ["BUXL", "BUND", "SHATZ", "US30", "US20", "US10"]
loaded = {m: daily(m) for m in names}
R = pd.DataFrame({m: r for m, (r, _) in loaded.items()})
P = pd.DataFrame({m: p for m, (_, p) in loaded.items()})
common = R.loc["2015-12-04":"2024-03-28"].dropna()
y = common["BUXL"]
print(f"giorni in comune {len(common)}, volatilità annua del Buxl {y.std() * np.sqrt(252):.2%}")
for cols in (["BUND"], ["US30"], ["US20"], ["BUND", "SHATZ"], ["BUND", "US30"]):
    b, r2, te = fit(y, common[cols])
    print(f"giornaliero BUXL ~ {cols}: beta {np.round(b, 2)}, R² {r2:.3f}, errore residuo annuo {te:.2%}")
weekly = (1 + R.loc["2015-12-04":"2024-03-28"].fillna(0)).resample("W-FRI").prod() - 1
for c in ["BUND", "US30", "US20"]:
    b, r2, _ = fit(weekly["BUXL"], weekly[[c]])
    print(f"settimanale BUXL ~ {c}: beta {b[0]:.2f}, R² {r2:.3f}")
print("beta del Buxl sul Bund per anno (giornaliero):")
for year, g in common.groupby(common.index.year):
    b, r2, _ = fit(g["BUXL"], g[["BUND"]])
    print(f"  {year}: beta {b[0]:.2f}, R² {r2:.2f}, giorni {len(g)}")
print("primo prezzo: BUND", P["BUND"].first_valid_index().date(), "SHATZ", P["SHATZ"].first_valid_index().date(),
      "US30", P["US30"].first_valid_index().date(), "BUXL", P["BUXL"].first_valid_index().date())
