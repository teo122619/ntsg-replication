"""Il file di uscita: `serie.csv`, una riga per giorno di calcolo."""
from pathlib import Path

import pandas as pd

from ntsg.index import BASE_LEVEL

# Total expense ratio annuo di NTSG (factsheet WisdomTree del 30/10/2026): l'indice non ha costi, l'ETF sì.
TER = 0.0025


def net_of_ter(level: pd.Series, ter: float = TER) -> pd.Series:
    """Livello al netto del TER, maturato ogni giorno di calendario come nel NAV di un fondo.

    Fra due giorni di calcolo distanti `n` giorni di calendario il livello netto segue il rendimento
    dell'indice e perde `(1 - ter/365) ** n`: il fine settimana costa tre giorni di commissione.
    """
    calendar_days = level.index.to_series().diff().dt.days.fillna(0).to_numpy()
    return level * (1 - ter / 365) ** calendar_days.cumsum()


def data_notes(flags: pd.DataFrame) -> pd.Series:
    """Una nota per giorno coi futures il cui rendimento non viene dal dato ordinario.

    Esempio: "BUXL:proxy US10:fronte". Marcatori: `proxy` Buxl stimato come 2 × Bund (fino al
    2015-12-03); `fronte` rendimento dal contratto principale di pysystemtrade, diverso da quello
    dell'indice; `mancante` nessun prezzo utilizzabile, rendimento 0 recuperato il giorno dopo;
    `chiuso` mercato chiuso, rendimento 0.
    """
    def note(row: pd.Series) -> str:
        return " ".join(f"{name}:{flag}" for name, flag in row.items() if flag)
    return flags.fillna("").apply(note, axis=1)


def write_series(result: pd.DataFrame, msci: pd.Series, notes: pd.Series, path: Path) -> Path:
    """Scrive la serie, col livello al netto del TER dell'ETF e l'MSCI World Net TR ribasato a 1000 alla
    data base per confronto."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    msci = msci.reindex(result.index)
    table = result.copy()
    table.insert(1, "level_net", net_of_ter(result["level"]))
    table.insert(2, "msci_world_netr", msci / msci.iloc[0] * BASE_LEVEL)
    table["data_notes"] = notes.reindex(result.index).fillna("")
    # 10 cifre significative: oltre il rumore dell'aritmetica, sotto ogni precisione dei dati.
    table.to_csv(path, index_label="date", float_format="%.10g")
    return path
