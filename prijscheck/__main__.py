"""Prijscheck – prijslijsten beoordelen.

Gebruik:
  python -m prijscheck                       start het programma (venster in de browser)
  python -m prijscheck vergelijk             vergelijk de twee nieuwste PDF's in ./prijslijsten
  python -m prijscheck vergelijk OUD NIEUW   vergelijk twee specifieke PDF's
  python -m prijscheck trend [--zoek TEKST]  trend over alle PDF's in ./prijslijsten
  python -m prijscheck controleer PDF        alleen inlezen + validatie (test na regelwijziging)
"""
from __future__ import annotations

import argparse
import sys
import webbrowser
from pathlib import Path

from . import __version__
from .parser import lees_met_cache
from .rapport import html_vergelijking, excel_vergelijking
from .regels import laad_regels
from .marge import laad_tabel
from .trend import bereken, html_trend
from .vergelijk import vergelijk

from . import paden

BASIS = paden.BASIS


def lees_alle(map_: Path, regels, cache) -> list:
    pdfs = sorted(map_.glob("*.pdf")) + sorted(map_.glob("*.PDF"))
    if not pdfs:
        sys.exit(f"Geen PDF's gevonden in {map_}")
    lijsten, fouten = [], []
    for p in pdfs:
        try:
            lijsten.append(lees_met_cache(p, regels, cache))
        except ValueError as ex:
            fouten.append(str(ex))
    for f in fouten:
        print("OVERGESLAGEN:", f, file=sys.stderr)
    # Guardrail: twee bestanden met dezelfde datum = dubbel of verkeerd benoemd
    gezien = {}
    for l in lijsten:
        if l.datum in gezien:
            sys.exit(f"Twee prijslijsten met dezelfde datum {l.datum}: {gezien[l.datum]} en {l.bestand}. Verwijder er één.")
        gezien[l.datum] = l.bestand
    return sorted(lijsten, key=lambda l: l.datum)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="prijscheck", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--regels", type=Path, default=BASIS / "regels.yaml")
    ap.add_argument("--map", type=Path, default=BASIS / "prijslijsten", help="map met PDF-prijslijsten")
    ap.add_argument("--uit", type=Path, default=BASIS / "rapporten", help="map voor rapporten")
    ap.add_argument("--niet-openen", action="store_true", help="rapport niet automatisch in browser openen")
    ap.add_argument("--versie", action="version", version=f"prijscheck {__version__}")
    sub = ap.add_subparsers(dest="cmd")
    v = sub.add_parser("vergelijk")
    v.add_argument("oud", type=Path, nargs="?")
    v.add_argument("nieuw", type=Path, nargs="?")
    t = sub.add_parser("trend")
    t.add_argument("--zoek", help="artikelnummer of deel van artikelnaam, bv. 'AZOLLA'")
    c = sub.add_parser("controleer")
    c.add_argument("pdf", type=Path)
    sub.add_parser("app", help="programma starten (standaard)")
    a = ap.parse_args(argv)
    if a.cmd in (None, "app"):
        from .app import start
        start(openen=not a.niet_openen)
        return
    paden.zorg_voor_mappen()

    regels = laad_regels(a.regels)
    cache = paden.CACHE
    a.uit.mkdir(parents=True, exist_ok=True)
    print(f"Regels versie {regels.get('versie')} ({a.regels})")

    if a.cmd == "controleer":
        from .parser import lees_pdf
        l = lees_pdf(a.pdf, regels)
        print(f"{l.bestand}: {l.leverancier}, datum {l.datum}, {len(l.artikelen)} artikelen, "
              f"{len(l.onleesbaar)} onleesbaar, {len(l.ongeldige_prijs)} ongeldige prijs, {len(l.dubbel)} dubbel")
        for x in l.meldingen + l.onleesbaar + l.ongeldige_prijs:
            print("  -", x)
        return

    if a.cmd == "trend":
        lijsten = lees_alle(a.map, regels, cache)
        t = bereken(lijsten, regels, a.zoek)
        naam = f"trend_{lijsten[-1].datum:%Y-%m-%d}{'_' + ''.join(ch for ch in a.zoek if ch.isalnum()) if a.zoek else ''}.html"
        uit = html_trend(t, a.uit / naam, a.zoek)
        print(f"Trend: {len(lijsten)} lijsten, {len(t['reeksen'])} artikelen → {uit}")
    else:
        if a.cmd == "vergelijk" and a.oud and a.nieuw:
            oud, nieuw = (lees_met_cache(p, regels, cache) for p in (a.oud, a.nieuw))
            if oud.datum > nieuw.datum:
                print("Let op: volgorde omgedraaid op basis van datum in de PDF.")
                oud, nieuw = nieuw, oud
        else:
            # KEUZE: standaard de twee nieuwste lijsten op datum uit de PDF (niet op bestandsdatum)
            lijsten = lees_alle(a.map, regels, cache)
            if len(lijsten) < 2:
                sys.exit("Minimaal twee prijslijsten nodig in " + str(a.map))
            oud, nieuw = lijsten[-2], lijsten[-1]
        volumes = laad_tabel(paden.gegevensbestand("volumes"))
        res = vergelijk(oud, nieuw, regels, volumes)
        stam = f"vergelijking_{oud.datum:%Y-%m-%d}_{nieuw.datum:%Y-%m-%d}"
        uit = html_vergelijking(res, regels, a.uit / f"{stam}.html")
        xl = excel_vergelijking(res, a.uit / f"{stam}.xlsx")
        s = res.samenvatting["totaal"]
        print(f"{oud.bestand} → {nieuw.bestand}: {s['gestegen']} gestegen, {s['gedaald']} gedaald, "
              f"{len(res.nieuwe)} nieuw, {len(res.vervallen)} vervallen, "
              f"{sum(bool(m.vlaggen) for m in res.mutaties)} met vlag")
        print(f"Rapport: {uit}\nExcel:   {xl}")
    if not a.niet_openen:
        webbrowser.open(uit.resolve().as_uri())


if __name__ == "__main__":
    main()
