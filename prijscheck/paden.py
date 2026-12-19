"""Alle mappen en bestanden op één plek."""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    # Geïnstalleerd programma (Windows Setup of Mac-app).
    # KEUZE: gegevens in de thuismap (~/Prijscheck, op Windows C:\Users\<naam>\Prijscheck),
    # niet naast het programma. Zo kan een nieuwe versie het programma vervangen
    # of verwijderen zonder prijslijsten en geschiedenis te raken, en hoeft het
    # programma nooit in een beveiligde map (Program Files, Apps) te schrijven.
    _PROG = Path(sys.executable).resolve().parent
    MEEGELEVERD = Path(getattr(sys, "_MEIPASS", _PROG))
    if (_PROG / "prijslijsten").is_dir():   # oude installatie (map naast de .exe): blijft werken
        BASIS = _PROG
    else:
        BASIS = Path.home() / "Prijscheck"
        BASIS.mkdir(parents=True, exist_ok=True)
else:
    MEEGELEVERD = Path(__file__).resolve().parent.parent
    if (MEEGELEVERD / ".geinstalleerd").exists():
        # Geïnstalleerd met installeer-windows.ps1: programma wordt bij elke update
        # vervangen, dus gegevens apart in de thuismap (zie boven).
        BASIS = Path.home() / "Prijscheck"
        BASIS.mkdir(parents=True, exist_ok=True)
    else:                                      # ontwikkelen / Python-versie in één map
        BASIS = MEEGELEVERD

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
