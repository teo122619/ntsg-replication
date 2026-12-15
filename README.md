# ntsg-replication

Ricostruzione giornaliera, dal 2008-02-29 al 2024-03-28 e in USD, del **WisdomTree Global Efficient Core Index**, l'indice dell'ETF NTSG. L'indice esiste solo dal 2024-07-31: prima di quella data questa è una ricostruzione con le regole del regolamento WisdomTree (*Rules-Based Methodology*, novembre 2026, pp. 104–113) e con dati pubblici.

> **Avvertenza.** Progetto indipendente di ricerca, senza legami con WisdomTree, MSCI o le altre fonti citate; i nomi degli indici e dei prodotti sono marchi dei rispettivi proprietari. È una ricostruzione storica e ipotetica, non il livello ufficiale dell'indice né il rendimento dell'ETF, e non è una consulenza o una raccomandazione d'investimento.

Il portafoglio è un 60/40 portato a leva 1,5:

| Parte | Peso sul NAV | Contenuto |
|---|---:|---|
| Azioni | 90% | MSCI World Net TR in USD, al posto della componente azionaria WisdomTree |
| Bond | 60% di nozionale | otto futures governativi: Treasury 2, 10 e 30 anni; Schatz, Bund, Buxl; Long Gilt; JGB 10 anni |
| Liquidità | 10% | depositi overnight in USD, EUR, GBP, JPY, collaterale dei futures |

L'esposizione totale è del 150%: i futures non richiedono capitale e il loro rendimento è già al netto del costo di finanziamento. Il nozionale si divide fra le valute coi pesi di USD, EUR, GBP e JPY nell'MSCI World, e dentro una valuta in parti uguali fra i suoi futures. Ribilanciamento trimestrale (fine febbraio, maggio, agosto, novembre) e straordinario quando le azioni escono da 85–95% del NAV o il nozionale bond da 55–65%.

## Risultati

Dal 2008-02-29 al 2024-03-28, con i dati scaricati da `python -m ntsg.scarica`:

| | Indice ricostruito (`level`) | Al netto del TER (`level_net`) | MSCI World Net TR |
|---|---:|---:|---:|
| Rendimento totale | 249,2% | 235,4% | 223,0% |
| Rendimento annuo composto | 8,09% | 7,82% | 7,57% |
| Volatilità annua | 15,1% | 15,1% | 17,4% |
| Drawdown massimo (2008-05-19 → 2009-03-09) | −48,4% | −48,5% | −55,1% |
| Ritorno al massimo precedente | febbraio 2011 | febbraio 2011 | gennaio 2013 |
| Mese peggiore (ottobre 2008) | −17,5% | −17,5% | −19,0% |

Ribilanciamenti: 64 trimestrali e 39 straordinari, tutti per la fascia dei bond. Volatilità sui giorni di calcolo effettivi, 260,9 l'anno.

| Anno | Indice % | MSCI World % |
|---|---:|---:|
| 2008 (dal 29-02) | −28,5 | −35,4 |
| 2009 | 24,7 | 30,0 |
| 2010 | 15,3 | 11,8 |
| 2011 | 2,4 | −5,5 |
| 2012 | 16,7 | 15,8 |
| 2013 | 21,0 | 26,7 |
| 2014 | 9,8 | 4,9 |
| 2015 | −0,5 | −0,9 |
| 2016 | 8,1 | 7,5 |
| 2017 | 21,6 | 22,4 |
| 2018 | −7,7 | −8,7 |
| 2019 | 28,1 | 27,7 |
| 2020 | 19,5 | 15,9 |
| 2021 | 17,7 | 21,8 |
| 2022 | −24,1 | −18,1 |
| 2023 | 21,6 | 23,8 |
| 2024 (al 28-03) | 6,6 | 8,8 |

## Uso

Serve Python ≥ 3.11. Dalla radice del repository:

    python -m venv .venv && .venv/bin/pip install -e '.[dev]'     # oppure: uv venv .venv && uv pip install -e '.[dev]'
    .venv/bin/python -m ntsg.scarica       # 43 file, circa 35 MB, in dati/
    .venv/bin/python -m ntsg               # scrive output/serie.csv
    .venv/bin/pytest

`python -m ntsg.scarica` controlla lo sha256 di ogni file contro quello da cui vengono i risultati sopra e non riscarica i file già a posto; se una fonte ha rivisto i dati storici, il file resta ma il comando lo segnala ed esce con codice 1. Entrambi i comandi accettano `--dati <cartella>` (default `dati/`); `python -m ntsg` anche `--out <cartella>` (default `output/`). I test sui dati veri girano solo se i dati ci sono, in `dati/` o nella cartella indicata da `NTSG_DATI`.

## Dati

Non sono nel repository: i livelli MSCI non sono ridistribuibili, e ognuno li scarica dalle fonti alle loro condizioni d'uso. URL e sha256 di ogni file sono in [`src/ntsg/fonti.json`](src/ntsg/fonti.json).

| Percorso in `dati/` | Fonte |
|---|---|
| `msci/world-990100-netr-usd-daily.json` | MSCI World Net TR USD giornaliero, endpoint `getLevelDataForGraph` di msci.com |
| `msci/price-usd-daily/<codice>.json` | indici di prezzo USD dell'MSCI World (990100) e dei 24 paesi sviluppati (codici in `src/ntsg/weights.py`) |
| `pysystemtrade-bbf5cf8/multiple_prices_csv/<FUTURE>.csv` | prezzi dei futures di [pysystemtrade](https://github.com/pst-group/pysystemtrade), commit `bbf5cf8` (dati fino al 2024-03-28) |
| `cambi/fred-DEXUSEU.csv`, `fred-DEXUSUK.csv`, `fred-DEXJPUS.csv` | cambi FRED H.10 (mezzogiorno di New York) |
| `tassi/fred-SOFR.csv`, `fred-DFF.csv`, `fred-IUDSOIA.csv` | SOFR, Fed funds effettivo, SONIA (FRED) |
| `tassi/ecb-estr.csv`, `ecb-eonia.csv` | €STR ed EONIA (Data Portal BCE) |
| `tassi/boj-call-rate.csv` | call rate overnight non garantito (Banca del Giappone, serie `FM01 STRDCLUCON`) |

Con `--verifiche` si scaricano anche le serie degli script di verifica (13 file): cambi e Ultra Bond di pysystemtrade, rendimenti dei titoli di Stato di FRED, BCE, Bank of England e Ministero delle Finanze giapponese, posizioni correnti dell'ETF iShares URTH.

## Uscita: `serie.csv`

Una riga per giorno di calcolo dell'MSCI World. Pesi in frazione del NAV.

| Colonna | Significato |
|---|---|
| `level` | livello dell'indice ricostruito, base 1000 al 2008-02-29 |
| `level_net` | `level` al netto del TER dell'ETF (0,25% annuo), maturato ogni giorno di calendario: fra due giorni di calcolo distanti *n* giorni il fattore è (1 − 0,0025/365)^*n* |
| `msci_world_netr` | MSCI World Net TR USD ribasato a 1000, per confronto |
| `rebalance` | `base`, `trimestrale`, `straordinario` o vuoto |
| `equity_pre`, `bonds_notional_pre` | azioni e nozionale bond alla chiusura, prima dell'eventuale ribilanciamento |
| `equity`, `cash`, `variation_margin` | azioni, depositi e margine di variazione (profitti e perdite dei futures dall'ultimo ribilanciamento) dopo la chiusura; sommano a 1 |
| `bonds_notional` | nozionale totale dei futures |
| `notional_<FUTURE>` | nozionale di ciascun future: US2, US10, US20, SHATZ, BUND, BUXL, GILT, JGB |
| `cash_<VALUTA>` | depositi in USD, EUR, GBP, JPY |
| `data_notes` | futures con un rendimento non ordinario quel giorno: `proxy` (Buxl = 2 × Bund fino al 2015-12-03), `fronte` (contratto principale di pysystemtrade diverso da quello dell'indice), `mancante` (nessun prezzo, rendimento 0 recuperato il giorno dopo), `chiuso` (mercato chiuso) |

Il file contiene i livelli dell'MSCI World (colonna `msci_world_netr`): come i dati, non va ridistribuito.

## Scelte rispetto al regolamento

In breve; la versione completa, con le prove, è in [`docs/scelte.md`](docs/scelte.md), e il regolamento è riassunto in [`docs/regolamento.md`](docs/regolamento.md).

- **Azioni**: MSCI World Net TR USD al posto della componente WisdomTree (1.500 titoli con esclusioni ESG).
- **Futures esteri**: il cambio tocca solo il profitto o la perdita del giorno, convertiti in dollari, come nell'economia di un future; il regolamento, letto alla lettera, darebbe l'esposizione valutaria sull'intero nozionale. Niente punti forward.
- **Buxl**: prima del 2015-12-04 pysystemtrade non ha prezzi; il rendimento è 2 × quello del Bund.
- **Pesi valutari**: per paese, ricavati dall'identità MSCI World = somma dei paesi (`src/ntsg/weights.py`), non per valuta di quotazione.
- **Chiusura dei futures**: ultima barra oraria del giorno fino alle 23:00 di Londra; per il JGB la riga delle 23:00 (`src/ntsg/futures.py`).
- **Cambi**: FRED H.10 al posto di quelli di pysystemtrade, che sono in ritardo di un giorno in lunghi tratti.
- **Tassi**: Fed funds effettivo prima del SOFR (2018-04-03), EONIA prima dell'€STR (2019-10-01), senza lo scarto di 8,5 pb con cui la BCE li collegava: il 2019-10-01 il tasso in euro scende di 8,5 pb per il cambio di definizione.
- **Soglia del 5%**: in punti assoluti, controllata alla chiusura di ogni giorno; quella dei bond sul nozionale vero in dollari.
- **Costi**: `level` è l'indice, senza costi; `level_net` toglie il TER dell'ETF (0,25% annuo) maturato giorno per giorno, come nel NAV del fondo. Pesi e ribilanciamenti restano quelli dell'indice.

## Verifiche

Script che giustificano le scelte sui dati veri, da lanciare dalla radice dopo `python -m ntsg.scarica --verifiche`, con `.venv/bin/python verifiche/<script>.py`:

| Script | Cosa mostra |
|---|---|
| `identita_trimestri.py` | l'identità World = somma dei paesi regge in tutti i 65 trimestri (errore sotto 1e-4); date di ingresso di Israele e uscita della Grecia |
| `proxy_buxl.py` | il Bund × 2 è la migliore proxy del Buxl (beta 2,12, R² 0,80 settimanale) |
| `allineamento.py` | ritardi di un giorno nei cambi e nella riga delle 23:00 dei futures di pysystemtrade, contro serie ufficiali |
| `costo_leva.py` | il future sul Treasury 2 anni rende come titolo − liquidità: il costo della leva è nel prezzo |
| `cambio_futures.py` | il cambio tocca solo il profitto giornaliero dei futures esteri, non il nozionale |
| `paese_o_valuta.py` | differenza fra pesi per paese e per valuta di quotazione sulle posizioni correnti di URTH |

## Struttura

| Percorso | Compito |
|---|---|
| `src/ntsg/calendar.py` | date di ribilanciamento e contratto detenuto |
| `src/ntsg/data.py` | caricatori dei file grezzi e riempimento dei festivi |
| `src/ntsg/futures.py` | chiusure giornaliere e rendimenti locali dei futures |
| `src/ntsg/weights.py` | pesi per paese e per valuta dell'MSCI World |
| `src/ntsg/index.py` | il portafoglio giorno per giorno e i ribilanciamenti |
| `src/ntsg/output.py`, `__main__.py` | il CSV e il comando |
| `src/ntsg/scarica.py`, `fonti.json` | download dei dati e controllo delle impronte |
| `docs/` | regolamento e scelte della ricostruzione |
| `verifiche/` | script di verifica |
| `tests/` | test con pytest |

## Licenza

Codice sotto licenza [MIT](LICENSE). La licenza riguarda solo il codice e la documentazione del repository, non i dati delle fonti.
