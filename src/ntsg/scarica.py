"""Scarica i dati grezzi dalle fonti pubbliche e ne controlla l'impronta sha256.

Uso: `python -m ntsg.scarica [--dati <cartella>] [--verifiche] [--forza]`

Le fonti stanno in `fonti.json`: per ogni file il percorso nella cartella dei dati, l'URL e, dove il
contenuto non cambia nel tempo, lo sha256 del file da cui vengono i risultati del README. Un file già
presente con l'impronta giusta non si riscarica (`--forza` lo riscarica comunque).

I certificati TLS sono quelli di `certifi`, così il download funziona anche col Python di python.org su
macOS, che non vede quelli di sistema. Lo User-Agent è quello standard di Python (FRED non risponde ad
altri); una fonte che lo rifiuta ne indica uno suo in `fonti.json` (campo `user_agent`).

Un'impronta diversa non ferma il download: il file resta e compare un avviso, perché la fonte può aver
rivisto i dati storici; i risultati possono allora scostarsi da quelli pubblicati. Il file della Banca
del Giappone porta l'ora del download nell'intestazione e la data dell'ultimo aggiornamento della serie
in ogni riga: la sua impronta si calcola solo sulle coppie data–valore (`"impronta_su": "date_valori_boj"`).

Gruppi: `base`, i file che servono a `python -m ntsg`; con `--verifiche` anche `verifiche`, le serie
esterne usate dagli script in `verifiche/`.

Codice di uscita: 0 se tutto è scaricato e le impronte tornano, 1 altrimenti.
"""
import argparse
import csv
import hashlib
import json
import ssl
import sys
import time
import urllib.error
import urllib.request
from functools import cache
from importlib import resources
from pathlib import Path

import certifi

ATTEMPTS = 3
TIMEOUT = 120


def load_sources() -> list[dict]:
    """Le fonti di `fonti.json`, nell'ordine del file."""
    return json.loads(resources.files("ntsg").joinpath("fonti.json").read_text(encoding="utf-8"))


def _boj_dates_values(data: bytes) -> bytes:
    """Le sole coppie data,valore di un CSV dell'API della Banca del Giappone, una per riga: dopo la
    riga `SERIES_CODE`, colonne 7 (AAAAMMGG) e 8 (valore o "null"), come le legge `ntsg.data`."""
    rows = csv.reader(data.decode("utf-8").splitlines())
    for row in rows:
        if row and row[0] == "SERIES_CODE":
            break
    return "".join(f"{row[6]},{row[7]}\n" for row in rows if len(row) >= 8).encode()


def digest(data: bytes, over: str | None = None) -> str:
    """sha256 del contenuto, o delle sole coppie data–valore se `over` è "date_valori_boj"."""
    if over == "date_valori_boj":
        data = _boj_dates_values(data)
    elif over is not None:
        raise ValueError(f"impronta sconosciuta: {over}")
    return hashlib.sha256(data).hexdigest()


@cache
def _tls() -> ssl.SSLContext:
    return ssl.create_default_context(cafile=certifi.where())


def _transient(exc: Exception) -> bool:
    """Errore che un nuovo tentativo può risolvere: timeout, connessione caduta, server in difficoltà.
    Non lo sono un certificato rifiutato o un 4xx."""
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code >= 500 or exc.code == 429
    if isinstance(exc, urllib.error.URLError):
        return not isinstance(exc.reason, ssl.SSLError)
    return isinstance(exc, (TimeoutError, ConnectionError))


def fetch(url: str, user_agent: str | None = None) -> bytes:
    """Contenuto dell'URL; fino a tre tentativi distanziati, solo per errori transitori."""
    request = urllib.request.Request(url, headers={"User-Agent": user_agent} if user_agent else {})
    attempt = 1
    while True:
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT, context=_tls()) as response:
                return response.read()
        except (urllib.error.URLError, OSError) as exc:
            if attempt == ATTEMPTS or not _transient(exc):
                raise
        time.sleep(2 * attempt)
        attempt += 1


def download(sources: list[dict], folder: Path, force: bool = False, get=fetch) -> int:
    """Scarica le fonti in `folder`; restituisce il numero di file falliti o con impronta diversa."""
    problems = 0
    for src in sources:
        path = folder / src["file"]
        expected = src.get("sha256")
        over = src.get("impronta_su")
        if path.is_file() and not force and (expected is None or digest(path.read_bytes(), over) == expected):
            print(f"  presente   {src['file']}")
            continue
        try:
            data = get(src["url"], src.get("user_agent"))
        except OSError as exc:
            print(f"  ERRORE     {src['file']}: {exc}", file=sys.stderr)
            problems += 1
            continue
        if not data:
            print(f"  ERRORE     {src['file']}: risposta vuota", file=sys.stderr)
            problems += 1
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".part")
        tmp.write_bytes(data)
        tmp.replace(path)
        if expected is None:
            print(f"  scaricato  {src['file']} (contenuto variabile, impronta non controllata)")
        elif digest(data, over) == expected:
            print(f"  scaricato  {src['file']}")
        else:
            print(f"  DIVERSO    {src['file']}: sha256 diverso da quello dei risultati pubblicati; "
                  "la fonte può aver rivisto i dati", file=sys.stderr)
            problems += 1
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ntsg.scarica",
                                     description="Scarica i dati grezzi della ricostruzione dell'indice di NTSG")
    parser.add_argument("--dati", type=Path, default=Path("dati"), help="cartella di destinazione (default: dati)")
    parser.add_argument("--verifiche", action="store_true", help="scarica anche le serie degli script di verifica")
    parser.add_argument("--forza", action="store_true", help="riscarica anche i file già presenti")
    args = parser.parse_args(argv)
    groups = {"base", "verifiche"} if args.verifiche else {"base"}
    sources = [s for s in load_sources() if s["gruppo"] in groups]
    print(f"{len(sources)} file in {args.dati}")
    problems = download(sources, args.dati, args.forza)
    if problems:
        print(f"{problems} file con problemi: vedi sopra", file=sys.stderr)
        return 1
    print("dati completi")
    return 0


if __name__ == "__main__":
    sys.exit(main())
