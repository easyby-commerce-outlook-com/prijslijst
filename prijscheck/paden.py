"""Alle mappen en bestanden op één plek."""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

if getattr(sys, "frozen", False) and sys.platform == "darwin":
    # Mac-app: KEUZE: gegevens in de thuismap (~/Prijscheck), niet in de app zelf.
    # Een .app mag niet in zichzelf schrijven (macOS zet hem vaak alleen-lezen),
    # en zo blijven de gegevens staan als de app door een nieuwe versie wordt vervangen.
    BASIS = Path.home() / "Prijscheck"
    BASIS.mkdir(parents=True, exist_ok=True)
    MEEGELEVERD = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
elif getattr(sys, "frozen", False):        # Windows .exe: alles naast de .exe
    BASIS = Path(sys.executable).resolve().parent
    MEEGELEVERD = Path(getattr(sys, "_MEIPASS", BASIS))
else:
    BASIS = Path(__file__).resolve().parent.parent
    MEEGELEVERD = BASIS

REGELS = BASIS / "regels.yaml"
PRIJSLIJSTEN = BASIS / "prijslijsten"               # goedgekeurde lijsten (archief)
WACHT = PRIJSLIJSTEN / "_te_controleren"            # geüpload, nog niet goedgekeurd
AFGEKEURD = PRIJSLIJSTEN / "_afgekeurd"             # afgekeurd: bewaard, niet gebruikt
HUIDIGE = PRIJSLIJSTEN / "huidige.txt"              # naam van de lijst waarmee vergeleken wordt
RAPPORTEN = BASIS / "rapporten"
GEGEVENS = BASIS / "gegevens"                       # margebestand, volumes
INSTELLINGEN = BASIS / "instellingen.json"
CACHE = BASIS / ".cache"
LOGBOEK = RAPPORTEN / "logboek.csv"
FOUTLOG = RAPPORTEN / "fouten.log"


def zorg_voor_mappen() -> None:
    for m in (PRIJSLIJSTEN, WACHT, AFGEKEURD, RAPPORTEN, GEGEVENS):
        m.mkdir(parents=True, exist_ok=True)
    if not REGELS.exists():                         # eerste start van de .exe
        shutil.copy(MEEGELEVERD / "regels.yaml", REGELS)


def gegevensbestand(soort: str) -> Path | None:
    """soort = 'marge' of 'volumes'; zoekt .xlsx of .csv in gegevens/"""
    for ext in (".xlsx", ".csv"):
        p = GEGEVENS / f"{soort}{ext}"
        if p.exists():
            return p
    return None
