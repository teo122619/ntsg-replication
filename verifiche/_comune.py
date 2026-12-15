"""Argomenti comuni degli script di verifica: la cartella dei dati (`--dati`, default `dati`)."""
import argparse
from pathlib import Path


def dati(description: str) -> Path:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--dati", type=Path, default=Path("dati"),
                        help="cartella dei dati di `python -m ntsg.scarica --verifiche` (default: dati)")
    folder = parser.parse_args().dati
    if not (folder / "msci").is_dir():
        parser.error(f"dati non trovati in {folder}: python -m ntsg.scarica --verifiche --dati {folder}")
    return folder
