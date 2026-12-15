"""Motore dell'indice: il portafoglio ricostruito giorno per giorno, posizione per posizione.

Il WisdomTree Global Efficient Core Index investe il capitale per il 90% in azioni e per il 10% in
depositi overnight, e aggiunge sopra un'esposizione pari al 60% del NAV in futures su titoli di Stato,
che non richiedono capitale: esposizione totale 150% (90% azioni + 60% bond).

Il motore tiene, in dollari:

- `equity`    valore delle azioni (MSCI World Net TR in USD);
- `cash[k]`   depositi nelle quattro valute USD, EUR, GBP, JPY, al tasso overnight e col rischio di cambio;
- `notional[j]` nozionale di ciascuno degli otto futures, convertito in dollari al cambio del giorno;
- `margin`    margine di variazione: profitti e perdite dei futures accreditati (o addebitati) giorno per
              giorno dall'ultimo ribilanciamento.

NAV = azioni + depositi + margine. Il nozionale non entra nel NAV: un future vale zero quando lo si apre
e produce solo il profitto o la perdita giornaliera. Il costo della leva non si calcola a parte, perché
è già nel prezzo del future: il prezzo a termine di un titolo è il prezzo a pronti più il costo di
finanziamento (repo) meno le cedole, quindi il rendimento di un future è il rendimento del titolo in
eccesso sul tasso di finanziamento. I depositi rendono il tasso overnight.

Il calcolo è algebricamente identico alla formula dei pesi derivati del regolamento (pp. 107–110,
`docs/regolamento.md`), con gli scostamenti dichiarati in `docs/scelte.md`:

- il future estero espone al cambio solo il profitto o la perdita del giorno, convertito in dollari,
  non l'intero nozionale, e non si aggiungono punti forward (scostamento 2);
- fra un ribilanciamento e l'altro si tiene un numero fisso di contratti: il nozionale in valuta segue
  il prezzo del future, quello in dollari anche il cambio;
- come nella formula del regolamento, il margine di variazione accumulato non matura interessi: torna
  nei depositi al ribilanciamento successivo.

Ribilanciamento (p. 110): trimestrale l'ultimo giorno di calcolo di febbraio, maggio, agosto e
novembre; straordinario alla chiusura del giorno in cui le azioni escono da 85–95% del NAV o il
nozionale dei bond da 55–65% (fascia di ±5 punti assoluti, `docs/scelte.md`; la fascia dei bond si
controlla sul nozionale vero in dollari).
"""
from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

# Gli otto futures per valuta, coi nomi di pysystemtrade: US2 = 2-Year T-Note (TU), US10 = 10-Year
# T-Note (TY), US20 = T-Bond (US, il «30 anni» classico), SHATZ/BUND/BUXL = Euro-Schatz/Bund/Buxl
# (Eurex), GILT = Long Gilt (ICE), JGB = JGB 10 anni (Osaka).
GROUPS = {"USD": ["US2", "US10", "US20"], "EUR": ["SHATZ", "BUND", "BUXL"], "GBP": ["GILT"], "JPY": ["JGB"]}
CURRENCIES = ["USD", "EUR", "GBP", "JPY"]
INSTRUMENTS = [i for group in GROUPS.values() for i in group]
CCY_OF = {i: ccy for ccy, group in GROUPS.items() for i in group}

TARGET = {"equity": 0.90, "bonds": 0.60, "cash": 0.10}   # pesi obiettivo sul NAV
BAND = 0.05                                              # scarto massimo, in punti assoluti
DAY_COUNT = {"USD": 360, "EUR": 360, "GBP": 365, "JPY": 360}   # base dei tassi overnight
BASE_LEVEL = 1000.0                                      # NAV (livello) della data base


@dataclass
class Inputs:
    days: pd.DatetimeIndex            # giorni di calcolo; days[0] è la data base
    equity: pd.Series                 # livello MSCI World Net TR USD su days
    fut_ret: pd.DataFrame             # rendimento giornaliero in valuta locale, una colonna per future
    fx: pd.DataFrame                  # USD per unità di EUR, GBP, JPY su days
    rates: pd.DataFrame               # tasso overnight in % annuo, colonne USD, EUR, GBP, JPY
    weights_at: Callable[[pd.Timestamp], pd.Series]   # pesi per valuta (USD, EUR, GBP, JPY) in un giorno


def _check_complete(inp: Inputs) -> None:
    """Errore leggibile se manca un valore: un NaN propagato renderebbe falsa tutta la serie dopo."""
    frames = (("azioni", inp.equity.to_frame("MSCI World")), ("futures", inp.fut_ret[INSTRUMENTS]),
              ("cambi", inp.fx[["EUR", "GBP", "JPY"]]), ("tassi", inp.rates[CURRENCIES]))
    for label, frame in frames:
        missing = frame.reindex(inp.days).isna()
        if missing.any().any():
            column = missing.columns[missing.any()][0]
            date = missing.index[missing[column]][0]
            raise ValueError(f"valore mancante in {label}, colonna {column}, il {date.date()}")


def _currency_weights(inp: Inputs, d: pd.Timestamp) -> np.ndarray:
    """Pesi USD, EUR, GBP, JPY per il ribilanciamento del giorno `d` (somma 1)."""
    weights = inp.weights_at(d).reindex(CURRENCIES)
    if weights.isna().any():
        raise ValueError(f"peso valutario mancante per {', '.join(weights.index[weights.isna()])} il {d.date()}")
    if abs(weights.sum() - 1.0) > 1e-9:
        raise ValueError(f"i pesi valutari del {d.date()} sommano a {weights.sum():.6f}, non a 1")
    return weights.to_numpy(dtype=float)


def run_index(inp: Inputs, rebalance: pd.DatetimeIndex) -> pd.DataFrame:
    """Livello dell'indice e composizione del portafoglio alla chiusura di ogni giorno di calcolo.

    Colonne, tutte in frazione del NAV salvo `level` e `rebalance`:
    - `level`: NAV, base 1000; `rebalance`: "base", "trimestrale", "straordinario" o vuoto;
    - `equity_pre`, `bonds_notional_pre`: azioni e nozionale bond alla chiusura, prima dell'eventuale
      ribilanciamento (mostrano lo scarto che lo ha fatto scattare);
    - `equity`, `cash`, `variation_margin`, `bonds_notional`: portafoglio detenuto dopo la chiusura;
    - `notional_<future>`, `cash_<valuta>`: dettaglio per contratto e per valuta.
    """
    _check_complete(inp)
    days = inp.days
    n = len(days)
    equity_index = inp.equity.reindex(days).to_numpy(dtype=float)
    fut_ret = inp.fut_ret.reindex(days)[INSTRUMENTS].to_numpy(dtype=float)
    fx = inp.fx.reindex(days).assign(USD=1.0)[CURRENCIES].to_numpy(dtype=float)
    rates = inp.rates.reindex(days)[CURRENCIES].to_numpy(dtype=float) / 100.0
    day_count = np.array([DAY_COUNT[c] for c in CURRENCIES], dtype=float)
    # Per ogni future: posizione della sua valuta in CURRENCIES e numero di futures della stessa valuta.
    ccy_of_future = np.array([CURRENCIES.index(CCY_OF[i]) for i in INSTRUMENTS])
    group_size = np.array([len(GROUPS[CCY_OF[i]]) for i in INSTRUMENTS], dtype=float)
    quarterly = set(pd.DatetimeIndex(rebalance))

    def target_portfolio(d: pd.Timestamp, nav: float) -> tuple[float, np.ndarray, np.ndarray]:
        """Azioni, depositi e nozionali dopo un ribilanciamento al giorno `d`.

        Azioni al 90% del NAV; depositi al 10% divisi secondo i pesi valutari; nozionale al 60% diviso
        fra le valute con gli stessi pesi e, dentro una valuta, in parti uguali fra i suoi futures.
        """
        w = _currency_weights(inp, d)
        cash = TARGET["cash"] * nav * w
        notional = TARGET["bonds"] * nav * w[ccy_of_future] / group_size
        return TARGET["equity"] * nav, cash, notional

    nav = np.empty(n)
    equity = np.empty(n)
    cash = np.empty((n, len(CURRENCIES)))
    notional = np.empty((n, len(INSTRUMENTS)))
    margin = np.zeros(n)
    equity_pre = np.empty(n)
    bonds_pre = np.empty(n)
    label = [""] * n

    nav[0] = BASE_LEVEL
    equity[0], cash[0], notional[0] = target_portfolio(days[0], BASE_LEVEL)
    equity_pre[0], bonds_pre[0] = TARGET["equity"], TARGET["bonds"]
    label[0] = "base"

    for t in range(1, n):
        fx_move = fx[t] / fx[t - 1]                  # rapporto dei cambi, USD per unità, per valuta
        fx_move_future = fx_move[ccy_of_future]

        # Azioni: seguono l'MSCI World Net TR in dollari.
        e = equity[t - 1] * equity_index[t] / equity_index[t - 1]

        # Futures: il profitto del giorno è nozionale × rendimento locale, convertito al cambio di oggi;
        # si accredita sul margine. Il nozionale segue prezzo e cambio (numero fisso di contratti).
        pnl = notional[t - 1] * fut_ret[t] * fx_move_future
        m = margin[t - 1] + pnl.sum()
        nt = notional[t - 1] * (1.0 + fut_ret[t]) * fx_move_future

        # Depositi: interesse semplice del tasso di ieri sui giorni di calendario trascorsi (weekend
        # compresi), poi rivalutazione al cambio.
        calendar_days = (days[t] - days[t - 1]).days
        c = cash[t - 1] * (1.0 + rates[t - 1] * calendar_days / day_count) * fx_move

        v = e + c.sum() + m
        equity_pre[t], bonds_pre[t] = e / v, nt.sum() / v

        if days[t] in quarterly:
            label[t] = "trimestrale"
        elif abs(equity_pre[t] - TARGET["equity"]) > BAND or abs(bonds_pre[t] - TARGET["bonds"]) > BAND:
            label[t] = "straordinario"
        if label[t]:
            # Alla chiusura il portafoglio torna ai pesi obiettivo; il margine accumulato confluisce
            # nel NAV da ridistribuire. Il roll trimestrale dei futures non cambia il nozionale.
            e, c, nt = target_portfolio(days[t], v)
            m = 0.0

        nav[t], equity[t], cash[t], notional[t], margin[t] = v, e, c, nt, m

    out = pd.DataFrame({
        "level": nav,
        "rebalance": label,
        "equity_pre": equity_pre,
        "bonds_notional_pre": bonds_pre,
        "equity": equity / nav,
        "cash": cash.sum(axis=1) / nav,
        "variation_margin": margin / nav,
        "bonds_notional": notional.sum(axis=1) / nav,
    }, index=days)
    for j, name in enumerate(INSTRUMENTS):
        out[f"notional_{name}"] = notional[:, j] / nav
    for k, ccy in enumerate(CURRENCIES):
        out[f"cash_{ccy}"] = cash[:, k] / nav
    return out
