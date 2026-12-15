"""Il nozionale dei futures esteri è esposto al cambio? Verifica sui dati veri.

Il motore (`src/ntsg/index.py`) accredita ogni giorno nozionale_USD(t-1) × r_locale(t) × FX(t)/FX(t-1),
cioè nozionale in valuta × r × FX(t): il cambio moltiplica solo il profitto del giorno. Tre controlli:

1. con i cambi veri e i rendimenti dei futures azzerati il margine di variazione resta zero ogni giorno:
   un movimento del cambio, da solo, non produce profitti o perdite sui futures;
2. il profitto in dollari dei futures si scompone in profitto al cambio di ieri + termine incrociato
   r × ΔFX; il termine incrociato è l'unico effetto del cambio e si misura in punti base l'anno;
3. regressione giornaliera del profitto in dollari dei futures sul profitto al cambio di ieri e sul
   movimento del cambio applicato al nozionale estero: coefficiente ≈ 1 sul primo e ≈ 0 sul secondo.
   A confronto, l'unica esposizione valutaria del collaterale: i depositi in EUR, GBP e JPY.

Uso: python verifiche/cambio_futures.py [--dati dati]

Atteso: margine nullo coi futures fermi, termine incrociato intorno a −1,25 pb l'anno, coefficiente sul
cambio del nozionale intorno a 0,0004; esposizione valutaria solo nei depositi (3,2% del NAV in media).
"""
import numpy as np
import pandas as pd

from _comune import dati
from ntsg.__main__ import END, START, build_inputs
from ntsg.index import CCY_OF, CURRENCIES, INSTRUMENTS, Inputs, run_index

inp, rebalance, _, _ = build_inputs(dati(__doc__.splitlines()[0]), START, END)
serie = run_index(inp, rebalance)
days = inp.days
years = (days[-1] - days[0]).days / 365.25
FOREIGN = [j for j in INSTRUMENTS if CCY_OF[j] != "USD"]

# 1. Cambi veri, futures fermi: il margine non si muove mai.
flat = Inputs(days=days, equity=inp.equity, fut_ret=inp.fut_ret * 0.0, fx=inp.fx, rates=inp.rates,
              weights_at=inp.weights_at)
flat_run = run_index(flat, rebalance)
fx = inp.fx.assign(USD=1.0)[CURRENCIES]
print("1. Futures fermi, cambi veri")
print(f"   margine massimo in valore assoluto: {flat_run['variation_margin'].abs().max():.1e} del NAV")
print("   cambi fra il primo e l'ultimo giorno: "
      + ", ".join(f"{k} {fx[k].iloc[-1] / fx[k].iloc[0] - 1:+.1%}" for k in ["EUR", "GBP", "JPY"]))

# 2. Scomposizione del profitto in dollari dei futures esteri, in frazione del NAV di ieri.
prev = serie.shift(1)
x = fx / fx.shift(1)
local = sum(prev[f"notional_{j}"] * inp.fut_ret[j] for j in FOREIGN)             # al cambio di ieri
usd = sum(prev[f"notional_{j}"] * inp.fut_ret[j] * x[CCY_OF[j]] for j in FOREIGN)  # come nel motore
cross = usd - local                                                               # r × ΔFX
fx_on_notional = sum(prev[f"notional_{j}"] * (x[CCY_OF[j]] - 1) for j in FOREIGN)
fx_on_cash = sum(prev[f"cash_{k}"] * (x[k] - 1) for k in ["EUR", "GBP", "JPY"])
frame = pd.DataFrame({"usd": usd, "local": local, "cross": cross, "fx_notional": fx_on_notional,
                      "fx_cash": fx_on_cash}).iloc[1:]
print("\n2. Futures esteri, contributi sommati in punti base l'anno")
for label, col in (("profitto in dollari (motore)", "usd"), ("profitto al cambio di ieri", "local"),
                   ("termine incrociato r × ΔFX", "cross"), ("cambio sui depositi esteri", "fx_cash")):
    print(f"   {label:<32} {frame[col].sum() / years * 1e4:+8.2f}")
print(f"   termine incrociato, giorno peggiore: {frame['cross'].abs().max() * 1e4:.2f} pb del NAV")

# 3. Regressione: profitto in dollari = a + b × profitto al cambio di ieri + c × cambio sul nozionale.
X = np.column_stack([np.ones(len(frame)), frame["local"], frame["fx_notional"]])
coef, *_ = np.linalg.lstsq(X, frame["usd"].to_numpy(), rcond=None)
resid = frame["usd"].to_numpy() - X @ coef
r2 = 1 - resid.var() / frame["usd"].var()
print("\n3. Regressione giornaliera del profitto in dollari dei futures esteri")
print(f"   b (profitto al cambio di ieri) = {coef[1]:.4f}, c (cambio sul nozionale) = {coef[2]:+.5f}, "
      f"R² = {r2:.6f}")
cash_beta = np.polyfit(frame["fx_notional"], frame["fx_cash"], 1)[0]
print(f"   per confronto, depositi esteri sul movimento del cambio pesato sul nozionale: {cash_beta:.3f}")

# Esposizioni medie in frazione del NAV.
notional_foreign = serie[[f"notional_{j}" for j in FOREIGN]].sum(axis=1)
cash_foreign = serie[["cash_EUR", "cash_GBP", "cash_JPY"]].sum(axis=1)
print("\nEsposizioni medie (frazione del NAV): "
      f"nozionale estero {notional_foreign.mean():.1%} (min {notional_foreign.min():.1%}, "
      f"max {notional_foreign.max():.1%}), di cui esposto al cambio 0; "
      f"depositi esteri {cash_foreign.mean():.1%} (min {cash_foreign.min():.1%}, max {cash_foreign.max():.1%})")
