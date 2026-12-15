"""Calendario dell'indice: date di ribilanciamento e contratto futures detenuto.

Il ribilanciamento trimestrale (e il roll) cade l'ultimo giorno di calcolo di febbraio,
maggio, agosto e novembre. Si detiene il primo contratto trimestrale (H, M, U, Z) e lo si
sostituisce col successivo dopo la chiusura del giorno di ribilanciamento.
Codici dei contratti come in pysystemtrade: AAAAMM00.
"""
import pandas as pd

REBALANCE_MONTHS = (2, 5, 8, 11)


def rebalance_dates(days: pd.DatetimeIndex, start: pd.Timestamp, end: pd.Timestamp) -> pd.DatetimeIndex:
    """Ultimo giorno di `days` in ciascun mese di ribilanciamento, compreso fra `start` ed `end`."""
    days = pd.DatetimeIndex(days).sort_values()
    last = pd.Series(days, index=days).groupby([days.year, days.month]).max()
    dates = [d for d in last if d.month in REBALANCE_MONTHS and start <= d <= end]
    return pd.DatetimeIndex(dates)


def _rebalance_day_of_month(year: int, month: int, days: pd.DatetimeIndex) -> pd.Timestamp | None:
    in_month = days[(days.year == year) & (days.month == month)]
    return in_month.max() if len(in_month) else None


def held_contract(d: pd.Timestamp, days: pd.DatetimeIndex) -> int:
    """Contratto detenuto dopo la chiusura di `d`.

    Il mese di scadenza è quello successivo al primo mese di ribilanciamento la cui data di
    ribilanciamento cade strettamente dopo `d`.
    """
    year, month = d.year, d.month
    while True:
        if month in REBALANCE_MONTHS:
            reb = _rebalance_day_of_month(year, month, days)
            # Mese senza giorni di calcolo noti (fuori dai dati): il ribilanciamento è ancora da venire.
            if reb is None or reb > d:
                expiry_year, expiry_month = (year, month + 1)
                return expiry_year * 10000 + expiry_month * 100
        month += 1
        if month == 13:
            year, month = year + 1, 1


def next_quarterly(code: int) -> int:
    """Contratto trimestrale successivo: 20081200 → 20090300."""
    year, month = code // 10000, (code // 100) % 100
    month += 3
    if month > 12:
        year, month = year + 1, month - 12
    return year * 10000 + month * 100
