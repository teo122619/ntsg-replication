"""Peso per paese contro peso per valuta di quotazione, sulle posizioni correnti di un ETF MSCI World.

Uso: python verifiche/paese_o_valuta.py [--dati dati]   (posizioni di iShares URTH: `--verifiche`)

`ntsg` divide futures e depositi fra le valute coi pesi per paese dell'MSCI World (l'identità World =
somma dei paesi dà solo quelli), mentre il regolamento parla di valuta. Lo script misura la differenza
sulle posizioni dell'ETF iShares MSCI World (URTH) alla data del file, che iShares aggiorna ogni giorno:
i numeri cambiano con la data. Alle posizioni dell'11 dicembre 2026: 13 titoli, 0,44% del World, tutti
quotati in USD; sui pesi riscalati su quattro valute USD +0,26 punti, EUR −0,12, GBP −0,13, JPY −0,02.
Non misura il 2008–2024, per cui le posizioni storiche non sono più pubbliche.
"""
import collections
import csv

from _comune import dati

EURO = {"Austria", "Belgium", "Finland", "France", "Germany", "Ireland", "Italy", "Netherlands",
        "Portugal", "Spain", "Greece", "Luxembourg"}
CCY = {"United States": "USD", "United Kingdom": "GBP", "Japan": "JPY", "Canada": "CAD", "Switzerland": "CHF",
       "Australia": "AUD", "Sweden": "SEK", "Denmark": "DKK", "Norway": "NOK", "Hong Kong": "HKD",
       "Singapore": "SGD", "Israel": "ILS", "New Zealand": "NZD"}
FOUR = ("USD", "EUR", "GBP", "JPY")


def num(s):
    return float(s.replace(",", "")) if s not in ("-", "") else 0.0


path = dati(__doc__.splitlines()[0]) / "esterni" / "ishares-urth-holdings.csv"
lines = path.read_text(encoding="utf-8-sig").splitlines()
as_of = next((l.split(",", 1)[1].strip('"') for l in lines if l.startswith("Fund Holdings as of")), "?")
start = next(i for i, l in enumerate(lines) if l.startswith("Ticker,"))
rows = []
for r in csv.DictReader(lines[start:]):
    if r.get("Asset Class") != "Equity":
        continue
    loc = r["Location"]
    rows.append({"name": r["Name"], "loc": loc, "exch": r["Exchange"], "mv": num(r["Market Value"]),
                 "ccy_country": "EUR" if loc in EURO else CCY.get(loc, "?" + loc), "ccy_quote": r["Market Currency"]})

tot = sum(r["mv"] for r in rows)
by_country, by_quote = collections.Counter(), collections.Counter()
for r in rows:
    by_country[r["ccy_country"]] += r["mv"] / tot
    by_quote[r["ccy_quote"]] += r["mv"] / tot

print(f"posizioni al {as_of}: {len(rows)} titoli azionari, valore {tot:,.0f} USD")
print("\npeso % del totale  per paese  per quotazione  differenza")
for c in sorted(set(by_country) | set(by_quote), key=lambda c: -by_country.get(c, 0)):
    print(f"  {c:6s} {by_country[c] * 100:10.3f} {by_quote[c] * 100:12.3f} {(by_quote[c] - by_country[c]) * 100:+11.3f}")


def rescale(d):
    s = sum(d[c] for c in FOUR)
    return {c: d[c] / s * 100 for c in FOUR}


rc, rq = rescale(by_country), rescale(by_quote)
print("\nriscalati su quattro valute   per paese  per quotazione  differenza (punti)")
for c in FOUR:
    print(f"  {c}  {rc[c]:10.2f} {rq[c]:12.2f} {rq[c] - rc[c]:+10.2f}")

print("\ntitoli con valuta di quotazione diversa da quella del paese (peso % del totale):")
diff = sorted((r for r in rows if r["ccy_country"] != r["ccy_quote"]), key=lambda r: -r["mv"])
for r in diff:
    print(f"  {r['mv'] / tot * 100:6.3f}  {r['name'][:38]:38s} {r['loc'][:16]:16s} {r['exch'][:28]:28s} "
          f"{r['ccy_country']}->{r['ccy_quote']}")
print(f"  totale: {sum(r['mv'] for r in diff) / tot * 100:.3f}% in {len(diff)} titoli")
