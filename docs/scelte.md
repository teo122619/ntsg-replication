# Scelte della ricostruzione

Ciò che la ricostruzione fa diversamente dal regolamento ([`regolamento.md`](regolamento.md)) o sceglie dove il regolamento tace, con le prove che lo giustificano. Gli script citati stanno in [`verifiche/`](../verifiche) e girano sui dati di `python -m ntsg.scarica --verifiche`.

## Scopo

Ricostruire l'andamento giornaliero del WisdomTree Global Efficient Core Index prima del suo lancio (2024-07-31), seguendo le regole del regolamento con dati pubblici. La serie non si confronta con i livelli ufficiali (WTNTSGN), che esistono solo dopo la fine dei dati usati.

## Dati e periodo

| Tema | Scelta |
|---|---|
| Valuta | tutto in **USD**; azioni senza copertura del cambio |
| Periodo | dal **2008-02-29**, primo ribilanciamento con tutti gli otto futures (lo Schatz parte il 2007-12-05), al **2024-03-28**, ultimo giorno coi prezzi di pysystemtrade |
| Azioni | **MSCI World Net TR USD** giornaliero al posto della componente WisdomTree (1.500 titoli con esclusioni ESG), di cui non esiste uno storico pubblico |
| Futures | solo [pysystemtrade](https://github.com/pst-group/pysystemtrade), commit `bbf5cf8` (ultimo aggiornamento dei dati 2024-05-01): l'unica fonte pubblica di prezzi giornalieri per contratto di tutti gli otto futures |
| Cambi | FRED H.10 della Fed (mezzogiorno di New York): `DEXUSEU`, `DEXUSUK`, `DEXJPUS` (il JPY si inverte) |
| Tassi | SOFR, €STR, SONIA e call rate overnight della Banca del Giappone, con i predecessori sotto |
| Costi | `level` è l'indice, senza costi; `level_net` toglie il TER di NTSG (0,25% annuo) maturato ogni giorno di calendario, (1 − 0,0025/365)^*n* fra due giorni di calcolo distanti *n* giorni. Pesi e ribilanciamenti non cambiano |

Mappa dei contratti in pysystemtrade: TU → `US2`, TY → `US10`, US → `US20` (il bond classico; `US30` è l'Ultra Bond), FGBS → `SHATZ`, FGBL → `BUND`, FGBX → `BUXL`, R → `GILT`, JBL → `JGB`.

## Scostamenti dal regolamento

1. **Proxy del Buxl.** pysystemtrade ha prezzi del Buxl solo dal 2015-12-04: prima il suo rendimento è quello del Bund × 2. Il passaggio avviene quel giorno, non al ribilanciamento, perché i pesi non cambiano, e la colonna `data_notes` marca i giorni con la proxy. Sui dati in comune 2015-12-04 → 2024-03-28 il beta del Buxl sul Bund è 2,12 con R² 0,80 sui rendimenti settimanali (1,89 e 0,64 sui giornalieri, sporcati dagli orari di chiusura disallineati), con un errore residuo di circa il 9% annuo su un contratto che pesa intorno al 3% del NAV. Treasury 30 anni (R² 0,39), Ultra Bond (0,27, e assente prima di marzo 2010) e Bund + Schatz (0,65, nessun guadagno) fanno peggio. Verifica: `proxy_buxl.py`.
2. **Il cambio non tocca il nozionale dei futures esteri.** La formula di p. 108 moltiplica l'intero rapporto di prezzo del future per il rapporto di cambio e aggiunge i punti forward spot/next: letta alla lettera darebbe all'indice l'esposizione valutaria su tutto il nozionale in EUR, GBP e JPY. La ricostruzione segue invece l'economia di un future: rendimento in valuta locale, con il cambio che tocca solo il profitto o la perdita del giorno, convertiti subito in dollari; niente punti forward. Sui dati veri, con i futures fermi e i cambi veri il margine di variazione resta esattamente zero; il termine incrociato rendimento × variazione del cambio vale −1,25 pb l'anno; l'unica esposizione valutaria della parte bond e liquidità sono i depositi in EUR, GBP e JPY, in media il 3,2% del NAV. Verifica: `cambio_futures.py`.
3. **Pesi valutari per paese**, non per valuta di quotazione. Uno storico dei pesi dell'MSCI World non è pubblico (l'archivio delle posizioni iShares non esiste più): i pesi si ricavano dagli indici di prezzo in USD dei 24 paesi sviluppati con l'identità World = somma dei paesi (`src/ntsg/weights.py`), che dà solo pesi per paese. Un titolo classificato in un paese ma quotato in un'altra valuta finisce quindi nella valuta del paese. Sulle posizioni dell'ETF URTH dell'11 dicembre 2026 riguarda 13 titoli su 1.212, lo 0,44% del World, tutti quotati in USD: sui pesi riscalati USD +0,26 punti, EUR −0,12, GBP −0,13, JPY −0,02, dell'ordine di 1 pb l'anno sull'indice. La composizione 2008–2024 è diversa e non è verificabile. Verifica: `paese_o_valuta.py`.

La liquidità di collaterale resta come da regolamento: quattro valute ai tassi overnight, con il proprio rischio di cambio e pesi uguali ai pesi valutari della componente obbligazionaria.

## Scelte dove il regolamento tace

- **Soglia del 5%**: in punti assoluti. Ribilanciamento straordinario alla chiusura del giorno in cui le azioni escono da 85–95% del NAV o il nozionale dei bond da 55–65%: componenti a 90/60/10, gruppi di futures e depositi ai pesi valutari di quel giorno (pesi del trimestre fatti derivare coi prezzi dei paesi), nessun roll.
- **Fascia dei bond sul nozionale vero**: la fascia 55–65% si controlla sul nozionale in dollari dei futures (somma delle colonne `notional_*`) diviso per il NAV, così l'esposizione resta davvero intorno al 150%. Con lo scostamento 2 il peso derivato della componente obbligazionaria non segue la rivalutazione in dollari del nozionale estero, e se ne discosta fino a 2 punti. Tutti i ribilanciamenti straordinari scattano per la fascia dei bond.
- **Pesi valutari del ribilanciamento trimestrale**: quelli alla chiusura della data di ribilanciamento, dopo la revisione MSCI, che cade anch'essa a fine febbraio, maggio, agosto e novembre.
- **Giorni di calcolo**: quelli dell'MSCI World; un mercato futures chiuso rende zero quel giorno, e un rendimento mancante si recupera il giorno dopo.
- **Roll**: alle date dell'indice (ultimo giorno di calcolo di febbraio, maggio, agosto, novembre). Il rendimento viene però dal contratto principale di pysystemtrade, che per Treasury e JGB rolla qualche giorno prima: nei giorni in cui il contratto usato è diverso da quello dell'indice (`fronte` in `data_notes`) la differenza fra scadenze vicine è di pochi punti base. Il motivo: i prezzi del contratto differito in pysystemtrade sono spesso fermi per giorni (JGB e Buxl), e col prezzo del contratto dell'indice il JGB accumulava un +10% fittizio. Il giorno in cui pysystemtrade cambia contratto, il nuovo si misura dall'ultimo giorno con un prezzo principale.
- **Costo della leva**: non si sottrae. Il prezzo a termine di un titolo incorpora il finanziamento (repo) meno le cedole, quindi il rendimento del future è già in eccesso sul tasso monetario. Sul Treasury 2 anni, 2008–2024: future +2,4%, titolo +16,8%, titolo − liquidità −0,7%. Sottrarre di nuovo il tasso sul 60% conterebbe due volte il costo. Verifica: `costo_leva.py`.
- **Tassi prima dei benchmark attuali**: Fed funds effettivo (FRED `DFF`) prima del SOFR (2018-04-03), con pochi punti base di differenza; EONIA prima dell'€STR (2019-10-01) così com'è, senza lo scarto fisso di 8,5 pb con cui la BCE collegava le due serie: il 2019-10-01 il tasso in euro scende di 8,5 pb per il cambio di definizione (effetto +0,1 pb l'anno, ribilanciamenti invariati). JPY su base 360, come nel regolamento.
- **Dati mancanti**: cambi e tassi dei giorni senza valore prendono l'ultimo disponibile solo entro 15 giorni di calendario; oltre è un errore. La chiusura legittima più lunga è la Golden Week 2019 (11 giorni); un file interrotto ferma il calcolo invece di essere esteso per anni.
- **Pesi valutari non affidabili**: se l'errore dell'identità World = somma dei paesi supera 1e-3 in un trimestre (una data di revisione sbagliata o un paese mancante), il comando si ferma. Sui dati veri il massimo è 6,8e-5. Israele entra a fine maggio 2010 e la Grecia esce con la revisione di novembre 2013. Verifica: `identita_trimestri.py`.

## Problemi dei dati di pysystemtrade

- **Chiusure non sincrone.** I file `multiple_prices` mescolano righe di chiusura stampate alle 23:00 di Londra e barre orarie, con righe in giorni di borsa chiusa. Regola del codice (`src/ntsg/futures.py`): per ogni contratto vale l'ultima barra oraria del giorno, e la riga delle 23:00 solo se quel giorno non ci sono barre orarie. Le barre dopo le 23:00 (US10 e US20 dal 2018, JGB alle 23:45 dal 2021) sono la seduta successiva e si scartano.
- **Riga delle 23:00 in ritardo.** Da fine 2018 a metà 2020 la riga delle 23:00 di US10, US20 e Bund (a tratti US2 e Schatz) riporta la chiusura del giorno prima, mentre le barre orarie sono allineate ai rendimenti dei titoli dello stesso giorno. Per il JGB vale invece la riga delle 23:00: le sue barre orarie fra le 07:00 e le 21:00 di Londra sono la seduta notturna di Osaka del giorno dopo. Verifica contro i rendimenti FRED, BCE, Bank of England e Ministero delle Finanze giapponese: `allineamento.py`.
- **Cambi di pysystemtrade, non usati.** Sono in ritardo di un giorno su EUR, GBP e JPY fino a febbraio 2016, da novembre 2016 a marzo 2018 e in gran parte del 2023–2024, con lo yen a scatti fino al 2015 (156 valori distinti in 2.088 giorni) e un buco di 30 giorni a marzo 2018 per EUR e JPY. Al loro posto i cambi FRED; nei festivi USA, circa 200 giorni su 4.194, il cambio resta quello del giorno prima e il movimento cade sul giorno dopo. Verifica: `allineamento.py`.

## Cosa non si fa

- Nessun confronto coi livelli ufficiali dell'indice o col NAV dell'ETF, che partono sette mesi dopo la fine dei dati.
- Nessuna lettura letterale della formula dei futures esteri, nemmeno come confronto.
- Nessun margine iniziale come vincolo: è coperto dalla liquidità effettiva (depositi + margine di variazione), che la fascia delle azioni tiene fra il 5% e il 15% del NAV.
- Quantità di contratti frazionarie, come nell'indice: un JGB intero corrisponde a circa 24 milioni di dollari di NAV.
