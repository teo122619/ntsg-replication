# Regole del WisdomTree Global Efficient Core Index

Sintesi del regolamento dell'indice, con le pagine. Ciò che la ricostruzione fa diversamente, o sceglie dove il regolamento tace, sta in [`scelte.md`](scelte.md).

NTSG (WisdomTree Global Efficient Core UCITS ETF USD Acc, ISIN IE00077IIPQ8, lanciato il 5 novembre 2024, TER 0,25%, replica fisica ottimizzata) segue il **WisdomTree Global Efficient Core Index (NTR)**, codice Bloomberg **WTNTSGN**, calcolato in USD da un calculation agent terzo non nominato nei documenti. La fonte normativa è la *WisdomTree Rules-Based Methodology* aggiornata a novembre 2026, sezione «Methodology Guide for Global Efficient Core Index», pp. 104–113; il supplemento del fondo (§1.9) e il factsheet al 30 ottobre 2026 ne riassumono le stesse regole. Le pagine citate sotto si riferiscono al regolamento, scaricabile da [wisdomtree.eu](https://www.wisdomtree.eu/en-gb/-/media/eu-media-files/documents/1604/wisdomtree-index-methodology-217.pdf).

## Struttura

L'indice somma tre componenti con pesi obiettivo che totalizzano il 160%:

| Componente | Peso obiettivo | Contenuto |
|---|---:|---|
| Azionaria | 90% | large cap dei mercati sviluppati tratte dal WisdomTree World UCITS Index, pesate per capitalizzazione, rendimento netto |
| Obbligazionaria | 60% nozionale | otto futures governativi di USA, Germania, Regno Unito e Giappone, scadenze da 2 a 30 anni |
| Liquidità | 10% | depositi overnight in USD, EUR, GBP e JPY, collaterale dei futures |

La componente azionaria e la liquidità sono finanziate (100% del capitale), i futures aggiungono il 60% di esposizione senza capitale: è un 60/40 portato a leva 1,5. La data base è il **31 luglio 2024**, valore base 1000 (p. 106). Prima di quella data l'indice non esiste: ogni serie precedente è una ricostruzione.

## Livello dell'indice

Il livello si calcola ogni giorno in cui le borse azionarie sono aperte, a chiusura, combinando i rendimenti delle tre componenti con pesi che derivano fra un ribilanciamento e l'altro (p. 107):

$$I_t = I_{t-1}\left(1 + \sum_{i=1}^{3} DW^i_{t-1}\left(\frac{IC^i_t}{IC^i_{t-1}} - 1\right)\right)$$

$$DW^i_t = \begin{cases} TW^i_r & \text{se } t \text{ è data di ribilanciamento} \\ DW^i_{t-1}\,\dfrac{IC^i_t}{IC^i_{t-1}}\,\dfrac{I_{t-1}}{I_t} & \text{altrimenti} \end{cases}$$

con $TW$ i pesi obiettivo (0,9; 0,6; 0,1), $DW$ i pesi derivati e $IC^i$ il valore della componente $i$. La somma dei pesi derivati non resta 1,6: con $s = \sum_i DW^i_{t-1}$ e $x = \sum_i DW^i_{t-1} R^i_t$ vale $\sum_i DW^i_t = (s + x)/(1 + x)$, quindi la leva lorda scende quando l'indice sale e cresce quando scende, come accade con un numero fisso di contratti (osservazione propria, derivata dalla formula).

### Componente azionaria

$$IC^{eq}_t = \frac{\sum_j S^j_t\, P^j_t\, C^j_t}{D_t}$$

con $S$ le azioni in indice, $P$ il prezzo in valuta locale, $C$ il cambio verso USD e $D$ il divisore (p. 107). L'universo (pp. 104–105, 110–113):

- società con attività principale e quotazione in USA, Austria, Belgio, Danimarca, Finlandia, Francia, Germania, Irlanda, Italia, Paesi Bassi, Norvegia, Portogallo, Spagna, Svezia, Svizzera, Regno Unito, Giappone (solo Tokyo Stock Exchange), Australia, Israele, Hong Kong, Singapore, Canada;
- capitalizzazione ≥ 100 milioni $ e volume mediano giornaliero ≥ 100.000 $ nei tre mesi prima della Screening Date (chiusura dell'ultimo giorno di borsa di novembre);
- azioni ordinarie, REIT, tracking stock e holding; esclusi ADR/GDR/EDR, LP, LLC, royalty trust, BDC, mortgage REIT, privilegiate, fondi chiusi, PFIC, ETF, warrant e diritti, società con fusioni pendenti e il titolo WisdomTree stesso; per più classi di azioni si tiene quella col volume mediano più alto;
- si prendono le prime **1.500** per capitalizzazione, poi si applicano le esclusioni ESG dell'Appendice A (Global Standards Screening, armi controverse, coinvolgimento significativo in carbone termico, tabacco, armi leggere, petrolio e gas non convenzionali);
- peso proporzionale alla capitalizzazione (piena; il fattore di investibilità si applica solo a titoli di mercati emergenti), con **cap al 10%** per titolo e redistribuzione proporzionale;
- fattore di liquidità: se volume mediano a tre mesi / peso < 400 milioni $, il peso si riduce a peso × fattore / 400 milioni $;
- **ricostituzione annuale a dicembre**: pesi fissati il terzo giorno lavorativo, in vigore dopo la chiusura dell'ottavo;
- rendimento **netto**: dividendi reinvestiti al netto della ritenuta per istituzioni non residenti senza trattati, secondo il calculation agent; i dividendi straordinari aggiustano il divisore;
- operazioni societarie dopo la chiusura del giorno precedente l'ex-date; delisting, fallimenti e acquisizioni da fuori indice escono con redistribuzione proporzionale; spin-off restano fino alla ricostituzione; IPO solo alla ricostituzione.

### Componente obbligazionaria

I contratti, fissi dal lancio (p. 106):

| Simbolo | Borsa | Valuta | Contratto |
|---|---|---|---|
| TU | CME | USD | 2-Year U.S. Treasury Note |
| TY | CME | USD | 10-Year U.S. Treasury Note |
| US | CME | USD | 30-Year U.S. Treasury Bond |
| FGBS | Eurex | EUR | Euro-Schatz |
| FGBL | Eurex | EUR | Euro-Bund |
| FGBX | Eurex | EUR | Euro-Buxl |
| R | ICE Futures Europe | GBP | Long Gilt |
| JBL | JPX (Osaka) | JPY | 10-year JGB |

Un contratto è ammesso se quotato su una borsa idonea, coperto dal calculation agent e con almeno 100 milioni $ di volume medio giornaliero e/o open interest (p. 105). Mancano il 5 anni USA (ZF), l'Ultra 10 e l'Ultra Bond, il Bobl e i Gilt corti.

Il valore della componente (pp. 107–108):

$$IC^{b}_t = IC^{b}_{t-1}\left(1 + \sum_{j=1}^{8} DWB^j_{t-1}\left(\frac{PB^j_t}{PB^j_{t-1}}\,\frac{C^j_t}{C^j_{t-1}} + SNP^j_{t-1} - 1\right)\right)$$

$$DWB^j_t = DWB^j_{t-1}\left(\frac{PB^j_t}{PB^j_{t-1}}\,\frac{C^j_t}{C^j_{t-1}} + SNP^j_{t-1}\right)\frac{IC^b_{t-1}}{IC^b_t}$$

dove $PB$ è il prezzo del future in valuta locale secondo il calendario di roll, $C$ il cambio verso USD e $SNP$ i punti forward spot/next lato ask della valuta contro USD divisi per 10.000 (EUR, GBP) o 100 (JPY), nulli per i contratti in USD. La parentesi del secondo membro è ricostruita: l'estrazione del PDF non la rende in modo univoco.

Lettura propria: il rendimento in USD di un future estero si calcola sull'intero nozionale convertito, più il carry dei punti forward. Il nozionale in EUR, GBP e JPY porta quindi un'esposizione valutaria piena, come un forward FX rinnovato ogni notte, coerente con la scelta del fondo di non coprire il cambio. La ricostruzione non segue questa lettura (scostamento 2 in [`scelte.md`](scelte.md)).

**Pesi dei futures** (p. 111). I contratti si raggruppano per valuta; il peso di ciascun gruppo è il peso della stessa valuta nella componente azionaria, riscalato sulle sole quattro valute USD, EUR, GBP e JPY; dentro il gruppo i contratti hanno **peso nozionale uguale**, senza ponderazione per duration. Si ribilancia l'ultimo giorno lavorativo di febbraio, maggio, agosto e novembre. Per ordine di grandezza: con pesi valutari di circa 80% USD, 10% EUR, 7% JPY e 3% GBP ciascun contratto USA vale circa il 16% del NAV, ciascun Eurex circa il 2%, il JGB circa il 4% e il Gilt quasi il 2% (stima, che dipende dai pesi effettivi).

**Roll** (p. 106). Si detiene il primo contratto trimestrale e lo si sostituisce col secondo in un giorno solo, dopo la chiusura dell'ultimo giorno lavorativo di febbraio, maggio, agosto e novembre, la stessa data del ribilanciamento trimestrale:

| Mese di calendario | Gen | Feb | Mar | Apr | Mag | Giu | Lug | Ago | Set | Ott | Nov | Dic |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Contratto detenuto | H | H | M | M | M | U | U | U | Z | Z | Z | H |

Il giorno del roll il rendimento si calcola sul contratto vecchio; dal giorno dopo su quello nuovo. Servono quindi, nel giorno del roll, i prezzi di chiusura di entrambi i contratti.

### Componente di liquidità

$$IC^{c}_t = IC^{c}_{t-1}\left(1 + \sum_{k=1}^{4} DWC^k_{t-1}\left(\left(1 + rate^k_{t-1}\,\frac{NCD(t-1,t)}{D_k}\right)\frac{C^k_t}{C^k_{t-1}} - 1\right)\right)$$

con $NCD$ i giorni di calendario fra due date di calcolo, $rate_{t-1}$ il tasso del giorno di calcolo precedente e pesi derivati come per le altre componenti (pp. 108–110). I pesi valutari della liquidità coincidono con quelli (riscalati) della componente obbligazionaria e si ribilanciano con essa.

| Valuta | Tasso | Ticker Bloomberg | $D$ |
|---|---|---|---:|
| USD | SOFR | SOFRRATE | 360 |
| EUR | €STR | ESTRON | 360 |
| GBP | SONIA | SONIO/N | 365 |
| JPY | Japan Overnight Call Rate (TONA) | MUTKCALM | 360 |

Cambi e punti forward seguono la pricing policy del calculation agent, che i documenti non descrivono.

## Ribilanciamento

- **Trimestrale**, ultimo giorno lavorativo di febbraio, maggio, agosto e novembre: le tre componenti tornano a 90/60/10, i gruppi valutari dei futures e della liquidità si riallineano ai pesi valutari azionari, i futures rollano. Date dalla base: 2024-08-30, 2024-11-29, 2025-02-28, 2025-05-30, 2025-08-29, 2025-11-28, 2026-02-27, 2026-05-29, 2026-08-31, 2026-11-30.
- **Straordinario**: se fra due ribilanciamenti l'allocazione azionaria e/o obbligazionaria devia di oltre il 5%, l'indice torna ai pesi obiettivo (p. 110).
- **Azionario annuale** a dicembre (selezione e pesi dei titoli), separato dal ribilanciamento trimestrale delle componenti.

## Ambiguità del regolamento

Otto punti che il regolamento non fissa; la scelta della ricostruzione è in corsivo.

1. **Soglia del 5%**: assoluta (90% → 85–95%) o relativa (90% ± 4,5 punti); controllata su quale data e con quale ritardo d'esecuzione. Il regolamento non lo dice; le date effettive si possono ricavare dai salti nei pesi dell'indice o dalle holding del fondo. *Scelta: punti assoluti, controllati alla chiusura di ogni giorno; il ribilanciamento avviene alla chiusura dello stesso giorno.*
2. **Pesi valutari azionari**: per valuta di quotazione o per paese; con quale fotografia (data del ribilanciamento o giorno prima). Le valute fuori dalle quattro (CAD, CHF, AUD, SEK, DKK, NOK, HKD, SGD, ILS) escono e le altre si riscalano. *Scelta: per paese, alla chiusura della data di ribilanciamento, dopo la revisione MSCI (scostamento 3).*
3. **Punti S/N**: divisi per 10.000 o 100 danno una differenza di prezzo, non un rendimento; per il JPY la quotazione è in yen per dollaro e il segno si inverte. Il termine va normalizzato sul cambio; impatto atteso dell'ordine del differenziale dei tassi per il peso della valuta, pochi punti base l'anno. *Scelta: nessun punto forward (scostamento 2).*
4. **Prezzi dei futures**: settlement ufficiale o ultimo prezzo; orari di chiusura diversi fra CME, Eurex, ICE e JPX, e fixing dei cambi (presumibilmente WM/Reuters delle 16 di Londra) non documentati. *Scelta: ultima barra oraria del giorno di pysystemtrade, riga delle 23:00 per il JGB; cambi FRED H.10 di mezzogiorno a New York.*
5. **Calendario**: «giorno lavorativo» e giorni di calcolo non sono definiti oltre a «quando le borse azionarie sono aperte». Il 31 agosto 2026 è festivo a Londra (bank holiday): il Gilt e la LSE sono chiusi il giorno del roll. *Scelta: giorni di calcolo dell'MSCI World; un mercato futures chiuso rende zero quel giorno.*
6. **Roll dentro il periodo di consegna**: per Treasury CME e Long Gilt il primo giorno di notice cade verso la fine del mese che precede la scadenza, quindi l'indice tiene il contratto in consegna fino all'ultimo giorno lavorativo (da verificare sui regolamenti delle borse). Sui prezzi dell'indice non incide; sulla replica investibile sì, perché il fondo deve rollare prima. *Scelta: roll alle date dell'indice; il rendimento viene dal contratto principale di pysystemtrade, con i giorni diversi segnalati.*
7. **WisdomTree World UCITS Index** (Bloomberg WTWOU, data base 31 luglio 2024, valore base 900): da verificare se coincide con la componente azionaria, così da usarne il livello netto al posto della ricostruzione titolo per titolo. *Scelta: superato, la componente azionaria è l'MSCI World Net TR.*
8. **Formula di deriva dei pesi obbligazionari**: posizione della parentesi (vedi sopra). *Scelta: superata dallo scostamento 2, i pesi derivano come un numero fisso di contratti.*

## Prestazioni pubblicate

Dal factsheet al 30 ottobre 2026, in USD: 2025 NAV +20,91%, indice +20,42%; dalla partenza del fondo NAV +12,78%, indice +12,71%; ultimi 12 mesi NAV +7,94%, indice +7,18%. Il fondo ha battuto l'indice nonostante il TER, presumibilmente per ritenute effettive sui dividendi inferiori a quelle convenzionali dell'indice o per prestito titoli: un dato da tenere presente se si usa il NAV come bersaglio secondario.
