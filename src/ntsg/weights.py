"""Pesi per valuta dell'MSCI World, che fissano come si dividono futures e depositi fra le valute.

Il regolamento assegna a ciascun gruppo di futures (e di depositi) il peso della sua valuta nella
componente azionaria, riscalato sulle sole USD, EUR, GBP e JPY. Uno storico dei pesi dell'MSCI World
non è pubblico, quindi lo si ricava dagli indici di prezzo in USD dei 24 paesi.

Fra due revisioni MSCI (fine febbraio, maggio, agosto, novembre, le stesse date dei ribilanciamenti)
il World si muove come un portafoglio di paesi comprato e tenuto:

    W_s / W_tk = Σ_c w_c(tk) · P_c,s / P_c,tk

lineare nei pesi w(tk) alla data di revisione tk. I pesi si stimano coi minimi quadrati non negativi
sui giorni del trimestre, con il vincolo di somma 1 aggiunto come riga molto pesata. L'errore massimo
dell'identità misura la qualità della stima (sui dati veri, sotto 1e-4 in tutti i 65 trimestri).
Si usano i prezzi del trimestre che segue tk: è un modo di leggere i pesi che l'indice aveva a tk, non
un'informazione sul futuro.
"""
import numpy as np
import pandas as pd
from scipy.optimize import nnls

FOUR = ["USD", "EUR", "GBP", "JPY"]
SUM_PENALTY = 1e3   # peso della riga «somma dei pesi = 1» nei minimi quadrati

# Codice MSCI (indice di prezzo USD) → valuta; "ALTRA" esce dalle quattro e si riscala.
COUNTRIES: dict[str, str] = {
    "984000": "USD",  # USA
    "982600": "GBP",  # Regno Unito
    "939200": "JPY",  # Giappone
    "904000": "EUR", "905600": "EUR", "924600": "EUR", "925000": "EUR", "928000": "EUR", "930000": "EUR",
    "937200": "EUR", "938000": "EUR", "952800": "EUR", "962000": "EUR", "972400": "EUR",
    # Austria, Belgio, Finlandia, Francia, Germania, Grecia, Irlanda, Italia, Paesi Bassi, Portogallo, Spagna
    "300400": "ALTRA", "903600": "ALTRA", "912400": "ALTRA", "920800": "ALTRA", "934400": "ALTRA",
    "955400": "ALTRA", "957800": "ALTRA", "975200": "ALTRA", "975600": "ALTRA", "998100": "ALTRA",
    # Israele, Australia, Canada, Danimarca, Hong Kong, Nuova Zelanda, Norvegia, Svezia, Svizzera, Singapore
}

NAMES: dict[str, str] = {
    "984000": "USA", "982600": "Regno Unito", "939200": "Giappone", "904000": "Austria", "905600": "Belgio",
    "924600": "Finlandia", "925000": "Francia", "928000": "Germania", "930000": "Grecia", "937200": "Irlanda",
    "938000": "Italia", "952800": "Paesi Bassi", "962000": "Portogallo", "972400": "Spagna", "300400": "Israele",
    "903600": "Australia", "912400": "Canada", "920800": "Danimarca", "934400": "Hong Kong",
    "955400": "Nuova Zelanda", "957800": "Norvegia", "975200": "Svezia", "975600": "Svizzera", "998100": "Singapore",
}

# Primo e ultimo trimestre (data t_k) in cui il paese entra nella stima; verificato su tutti i
# trimestri con `verifiche/identita_trimestri.py`.
MEMBERSHIP: dict[str, tuple[pd.Timestamp | None, pd.Timestamp | None]] = {
    "300400": (pd.Timestamp("2010-05-31"), None),  # Israele entra nell'MSCI World a fine maggio 2010
    "930000": (None, pd.Timestamp("2013-08-30")),  # Grecia esce con la revisione di novembre 2013
}


def estimate_country_weights(world: pd.Series, countries: pd.DataFrame, start: pd.Timestamp,
                             end: pd.Timestamp) -> tuple[pd.Series, float]:
    """Pesi per paese al giorno `start` (≥ 0, somma 1) ed errore massimo dell'identità su (start, end]."""
    p, w = countries.loc[start:end], world.loc[start:end]
    G = (p / p.iloc[0]).iloc[1:].to_numpy()
    g = (w / w.iloc[0]).iloc[1:].to_numpy()
    A = np.vstack([G, SUM_PENALTY * np.ones(G.shape[1])])
    y = np.concatenate([g, [SUM_PENALTY]])
    x, _ = nnls(A, y)
    x = x / x.sum()
    err = float(np.abs(g - G @ x).max()) if len(g) else 0.0
    return pd.Series(x, index=p.columns), err


def currency_weights(country_w: pd.Series) -> pd.Series:
    """Pesi USD, EUR, GBP, JPY riscalati a 1."""
    by_ccy = country_w.groupby(country_w.index.map(COUNTRIES)).sum()
    four = by_ccy.reindex(FOUR).fillna(0.0)
    return four / four.sum()


def _is_member(code: str, t_k: pd.Timestamp) -> bool:
    first, last = MEMBERSHIP.get(code, (None, None))
    return (first is None or t_k >= first) and (last is None or t_k <= last)


def quarterly_weights(world: pd.Series, countries: pd.DataFrame, rebalance: pd.DatetimeIndex,
                      data_end: pd.Timestamp) -> pd.DataFrame:
    """Per ogni t_k: pesi per paese, pesi per valuta riscalati, errore massimo dell'identità."""
    rows = {}
    for k, t_k in enumerate(rebalance):
        end = rebalance[k + 1] if k + 1 < len(rebalance) else data_end
        members = [c for c in countries.columns if _is_member(c, t_k)]
        w, err = estimate_country_weights(world, countries[members], t_k, end)
        w = w.reindex(countries.columns).fillna(0.0)
        rows[t_k] = pd.concat([w, currency_weights(w), pd.Series({"err": err})])
    return pd.DataFrame(rows).T


def drifted_currency_weights(country_w: pd.Series, countries: pd.DataFrame, t_k: pd.Timestamp,
                             s: pd.Timestamp) -> pd.Series:
    """Pesi per valuta al giorno `s` fatti derivare dai pesi per paese di `t_k`."""
    codes = country_w.index
    drifted = country_w * countries.loc[s, codes] / countries.loc[t_k, codes]
    return currency_weights(drifted / drifted.sum())
