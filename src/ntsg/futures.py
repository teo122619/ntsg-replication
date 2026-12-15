"""Rendimenti giornalieri in valuta locale degli otto futures, dai file `multiple_prices` di pysystemtrade.

Ogni file ha una riga per orario con tre coppie di colonne: il contratto principale (PRICE,
PRICE_CONTRACT), il successivo (FORWARD, FORWARD_CONTRACT) e quello usato per il carry (CARRY,
CARRY_CONTRACT). I prezzi sono quelli grezzi di ciascun contratto, non una serie aggiustata: il
rendimento di un giorno si misura quindi sempre su uno stesso contratto, e il roll non crea salti.

Il rendimento di un future è già un rendimento in eccesso sul tasso di finanziamento: il costo della
leva è dentro il prezzo, e il motore (`index.py`) non lo aggiunge.

Tre problemi dei dati, verificati contro i rendimenti dei titoli di Stato di FRED, BCE, BoE e MOF
(`verifiche/allineamento.py`), fissano la regola di chiusura giornaliera:

1. Le barre dopo le 23:00 (CME dal 2018, JGB dal 2021) sono la riapertura della seduta del giorno dopo:
   si scartano.
2. Da fine 2018 a metà 2020 la riga delle 23:00 di US10, US20 e Bund (a tratti US2 e Schatz) riporta
   la chiusura del giorno prima. Per ogni contratto vale quindi l'ultima barra oraria del giorno, e la
   riga delle 23:00 solo se quel contratto non ha barre orarie quel giorno (`hourly_first=True`).
3. Per il JGB la riga delle 23:00 è la chiusura della seduta diurna di Osaka, mentre le sue barre
   orarie fra le 07:00 e le 21:00 di Londra sono la seduta notturna del giorno dopo: per il JGB vale
   la riga delle 23:00 (`hourly_first=False`).

Inoltre i prezzi del contratto differito (FORWARD, CARRY) sono spesso fermi per giorni, soprattutto
per JGB e Buxl: il rendimento si prende dal contratto principale di pysystemtrade, che può differire
per pochi giorni intorno al roll da quello che detiene l'indice (scadenze vicine, pochi punti base di
differenza). I giorni in cui succede si segnalano.
"""
import numpy as np
import pandas as pd

from ntsg.calendar import held_contract, next_quarterly

# Coppie (prezzo, contratto). L'ordine conta: a parità di orario vince l'ultima, cioè PRICE.
PAIRS = (("CARRY", "CARRY_CONTRACT"), ("FORWARD", "FORWARD_CONTRACT"), ("PRICE", "PRICE_CONTRACT"))
CLOSE_STAMP = pd.Timedelta(hours=23)       # orario della riga di chiusura di pysystemtrade
CLOSE_AT_23 = {"JGB"}                      # futures la cui chiusura è la riga delle 23:00 (punto 3)

# Il Buxl ha prezzi in pysystemtrade solo dal 2015-12-04: prima il suo rendimento è stimato come
# 2 × quello del Bund (beta 2,12 e R² 0,80 sui rendimenti settimanali 2015–2024, `verifiche/proxy_buxl.py`).
BUXL_SWITCH = pd.Timestamp("2015-12-04")
BUXL_MULTIPLIER = 2.0


def _close_rows(raw: pd.DataFrame, hourly_first: bool) -> pd.DataFrame:
    """Righe che concorrono alla chiusura del giorno, secondo le regole 1–3 del modulo.

    Si tolgono le righe dopo le 23:00. Con `hourly_first`, nella riga delle 23:00 si cancella il
    prezzo di ogni contratto che quel giorno ha almeno una barra oraria (strettamente fra 00:00 e
    23:00) in una qualunque colonna: per quel contratto vale l'ultima barra oraria.
    """
    time_of_day = raw["DATETIME"] - raw["DATETIME"].dt.normalize()
    keep = time_of_day <= CLOSE_STAMP
    raw, time_of_day = raw[keep].copy(), time_of_day[keep]
    if not hourly_first:
        return raw

    date = raw["DATETIME"].dt.normalize()
    is_hourly = ((time_of_day > pd.Timedelta(0)) & (time_of_day < CLOSE_STAMP)).to_numpy()
    is_close_row = (time_of_day == CLOSE_STAMP).to_numpy()

    # Coppie (giorno, contratto) con almeno una barra oraria.
    with_bars = []
    for price_col, contract_col in PAIRS:
        ok = is_hourly & raw[price_col].notna().to_numpy() & raw[contract_col].notna().to_numpy()
        with_bars.append(pd.DataFrame({"date": date[ok], "contract": raw.loc[ok, contract_col].astype(np.int64)}))
    with_bars = pd.MultiIndex.from_frame(pd.concat(with_bars).drop_duplicates())

    for price_col, contract_col in PAIRS:
        key = pd.MultiIndex.from_arrays([date, raw[contract_col].fillna(-1).astype(np.int64)])
        has_bar = key.isin(with_bars)
        raw.loc[is_close_row & has_bar, price_col] = np.nan
    return raw


def daily_contract_prices(raw: pd.DataFrame, days: pd.DatetimeIndex,
                          hourly_first: bool = True) -> tuple[pd.DataFrame, pd.Series]:
    """Prezzo di chiusura di ogni contratto in ogni giorno di calcolo, da qualunque colonna.

    Restituisce i prezzi (righe = `days`, colonne = codici contratto AAAAMM00, NaN dove il contratto non
    ha prezzo) e, per ogni giorno, se il mercato aveva righe (aperto). Le righe di giorni che non sono
    giorni di calcolo (weekend, festivi MSCI) si scartano: il loro movimento cade sul giorno dopo.
    """
    raw = _close_rows(raw, hourly_first)
    parts = [raw[["DATETIME", p, c]].rename(columns={p: "price", c: "contract"}) for p, c in PAIRS]
    long = pd.concat(parts, ignore_index=True).dropna(subset=["price", "contract"])
    long["date"] = long["DATETIME"].dt.normalize()
    long = long[long["date"].isin(days)]
    long["contract"] = long["contract"].astype(np.int64)
    # Ordinamento stabile: a parità di orario resta l'ordine di PAIRS, quindi PRICE è l'ultimo.
    long = long.sort_values("DATETIME", kind="stable")
    last = long.groupby(["date", "contract"])["price"].last()
    prices = last.unstack("contract").reindex(days)
    is_open = pd.Series(days.isin(long["date"].unique()), index=days)
    return prices, is_open


def daily_front(raw: pd.DataFrame, days: pd.DatetimeIndex, hourly_first: bool = True) -> pd.DataFrame:
    """Contratto principale di pysystemtrade e suo prezzo di chiusura (colonna PRICE) per giorno.

    NaN nei giorni senza prezzo PRICE. Stessa regola di chiusura di `daily_contract_prices`.
    """
    rows = _close_rows(raw, hourly_first).dropna(subset=["PRICE", "PRICE_CONTRACT"])
    rows = rows.sort_values("DATETIME", kind="stable")
    last = rows.groupby(rows["DATETIME"].dt.normalize())[["PRICE_CONTRACT", "PRICE"]].last()
    return last.rename(columns={"PRICE_CONTRACT": "contract", "PRICE": "price"}).reindex(days)


def local_returns(prices: pd.DataFrame, is_open: pd.Series, front: pd.DataFrame,
                  days: pd.DatetimeIndex) -> pd.DataFrame:
    """Rendimento in valuta locale di ogni giorno di calcolo, col contratto usato e un marcatore.

    Regola, giorno per giorno:
    - mercato chiuso (nessuna riga): rendimento 0, marcatore "chiuso";
    - nessun prezzo principale: rendimento 0, marcatore "mancante"; il movimento cade sul primo giorno
      successivo con un prezzo, perché si misura sempre dall'ultimo prezzo noto dello stesso contratto;
    - contratto principale già visto: rendimento = prezzo di oggi / suo ultimo prezzo principale − 1;
    - pysystemtrade ha appena cambiato contratto principale: il nuovo contratto non ha un prezzo
      principale precedente, e lo si prende dalle altre colonne (`_return_after_switch`).

    Marcatore "" se il contratto usato è quello che detiene l'indice, "fronte" se è un altro (di solito
    pysystemtrade rolla qualche giorno prima del calendario dell'indice).
    """
    open_ = is_open.reindex(days).fillna(False).to_numpy(dtype=bool)
    front = front.reindex(days)
    front_contract = front["contract"].to_numpy()
    front_price = front["price"].to_numpy()

    ret = np.zeros(len(days))
    used = np.zeros(len(days), dtype=np.int64)
    flags = [""] * len(days)
    used[0] = held_contract(days[0], days)

    last_front_price: dict[int, float] = {}   # ultimo prezzo PRICE di ciascun contratto principale
    if pd.notna(front_contract[0]):
        last_front_price[int(front_contract[0])] = front_price[0]
    last_open = 0 if open_[0] else None                              # ultimo giorno con righe
    last_priced = 0 if open_[0] and pd.notna(front_contract[0]) else None   # ultimo con prezzo PRICE

    for i in range(1, len(days)):
        index_contract = held_contract(days[i - 1], days)   # contratto dell'indice durante il giorno i
        used[i] = index_contract
        if not open_[i]:
            flags[i] = "chiuso"
            continue
        flags[i] = "mancante"
        if pd.notna(front_contract[i]):
            contract, price = int(front_contract[i]), front_price[i]
            if contract in last_front_price:
                found = (price / last_front_price[contract] - 1.0, contract)
            else:
                found = _return_after_switch(prices, contract, price, index_contract, i, (last_priced, last_open))
            if found is not None:
                ret[i], used[i] = found
                flags[i] = "" if used[i] == index_contract else "fronte"
            last_front_price[contract] = price
            last_priced = i
        last_open = i
    return pd.DataFrame({"ret": ret, "contract": used, "flag": flags}, index=days)


def _return_after_switch(prices: pd.DataFrame, new_front: int, new_price: float, index_contract: int,
                         i: int, reference_days: tuple[int | None, int | None]) -> tuple[float, int] | None:
    """Rendimento del giorno `i` in cui pysystemtrade cambia contratto principale.

    Si cerca un contratto con un prezzo sia oggi sia in un giorno di riferimento: prima l'ultimo giorno
    con un prezzo principale (così un giorno senza PRICE non fa perdere il movimento), poi l'ultimo
    giorno di mercato aperto. Per ciascuno si provano, in ordine, il nuovo principale, il contratto
    dell'indice e il trimestrale successivo. Nessuna coppia di prezzi: None (rendimento 0).
    """
    def price_of(contract: int, day: int) -> float:
        if contract not in prices.columns:
            return np.nan
        return prices.iat[day, prices.columns.get_loc(contract)]

    references = [j for j in dict.fromkeys(reference_days) if j is not None]
    for j in references:
        for contract in (new_front, index_contract, next_quarterly(index_contract)):
            before = price_of(contract, j)
            today = new_price if contract == new_front else price_of(contract, i)
            if pd.notna(before) and pd.notna(today):
                return today / before - 1.0, contract
    return None


def with_buxl_proxy(buxl: pd.DataFrame, bund: pd.DataFrame, switch: pd.Timestamp = BUXL_SWITCH,
                    multiplier: float = BUXL_MULTIPLIER) -> pd.DataFrame:
    """Prima di `switch` il rendimento del Buxl è `multiplier` × quello del Bund, marcato "proxy"."""
    out = buxl.copy()
    before = out.index < switch
    out.loc[before, "ret"] = multiplier * bund.loc[before, "ret"]
    out.loc[before, "contract"] = bund.loc[before, "contract"]
    bund_flag = bund.loc[before, "flag"]
    out.loc[before, "flag"] = np.where(bund_flag == "", "proxy", "proxy;" + bund_flag)
    return out


def instrument_returns(raw: pd.DataFrame, name: str, days: pd.DatetimeIndex) -> pd.DataFrame:
    """Rendimenti locali (colonne `ret`, `contract`, `flag`) di un future dal suo file pysystemtrade."""
    hourly_first = name not in CLOSE_AT_23
    prices, is_open = daily_contract_prices(raw, days, hourly_first)
    return local_returns(prices, is_open, daily_front(raw, days, hourly_first), days)
