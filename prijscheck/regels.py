"""Regels laden en toepassen (categorie, familie, normalisatie)."""
from __future__ import annotations

import csv
import re
from pathlib import Path

import yaml


def laad_regels(pad: Path) -> dict:
    with open(pad, encoding="utf-8") as f:
        r = yaml.safe_load(f)
    # Guardrail: verplichte secties aanwezig?
    for sectie in ("inlezen", "vergelijken", "verpakking_rang", "categorieen", "trend"):
        if sectie not in r:
            raise ValueError(f"regels.yaml mist sectie '{sectie}'")
    k = r["vergelijken"]["klassen"]
    grenzen = [k["licht"], k["normaal"], k["sterk"], k["controleren"]]
    if grenzen != sorted(grenzen):
        raise ValueError("regels.yaml: klassegrenzen moeten oplopen (licht < normaal < sterk < controleren)")
    return r


def categorie(naam: str, regels: dict) -> str:
    woorden = set(re.split(r"[\s/()]+", naam.upper()))
    for cat, sleutels in regels["categorieen"].items():
        if any(s.upper() in woorden for s in sleutels or []):
            return cat
    return "Overig"


def familie(naam: str, regels: dict) -> str:
    n = regels["vergelijken"]["familie_woorden"]
    return " ".join(naam.upper().split()[:n])


_VISC = re.compile(r"(\d+W)-(\d+)")


def product_sleutel(naam: str, regels: dict) -> str:
    """Zelfde product, andere verpakking. KEUZE: viscositeit '10W-40' == '10W40',
    en verpakkingswoorden die soms in de naam staan (BIB, FLUIDBAG, BULK...) tellen niet mee."""
    s = _VISC.sub(r"\1\2", naam.upper())
    s = re.sub(r"\(.*?\)", " ", s)
    vormen = {v.upper() for v in regels["inlezen"]["verpakkingen"]}
    return " ".join(w for w in s.split() if w not in vormen)


def verpakkingsgroep(vorm: str) -> str:
    if vorm in ("BULK", "IBC", "FLUIDBAG", "CONTAINER"):
        return "Bulk/IBC"
    if vorm in ("VAT", "DRUM"):
        return "Vat/drum"
    if vorm in ("DS", "FLACON", "TUBE", "PATROON", "SPUITBUS", "DOOS"):
        return "Kleinverpakking"
    return "Can/blik/emmer"


def laad_volumes(pad: Path) -> dict[str, float]:
    """Optioneel: artikelnummer;liters_per_jaar (of komma-gescheiden)."""
    if not pad.exists():
        return {}
    tekst = pad.read_text(encoding="utf-8-sig")
    scheiding = ";" if tekst.count(";") >= tekst.count(",") else ","
    out = {}
    for rij in csv.reader(tekst.splitlines(), delimiter=scheiding):
        if len(rij) >= 2 and rij[0].strip().isdigit():
            try:
                out[rij[0].strip()] = float(rij[1].replace(".", "").replace(",", ".")) if scheiding == ";" else float(rij[1])
            except ValueError:
                pass
    return out
